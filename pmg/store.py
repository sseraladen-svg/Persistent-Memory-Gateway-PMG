"""The memory store: tiny chunks in SQLite, selected by full-text search inside a token budget."""
from __future__ import annotations

import atexit
import contextlib
import os
import json
import re
import sqlite3
import threading
import time
import weakref
from pathlib import Path
from typing import Optional

from . import classify, config, rules as rules_mod
from .ledger import Ledger
from .llm import Completer
from .textutil import est_tokens, make_gist, normalize, replaces, unique_keywords

SCHEMA = """
CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL, text TEXT NOT NULL, norm TEXT NOT NULL UNIQUE,
    tags TEXT NOT NULL DEFAULT '', key TEXT, importance INTEGER NOT NULL DEFAULT 3,
    created_at REAL NOT NULL, updated_at REAL NOT NULL,
    last_used REAL, uses INTEGER NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_chunks_key ON chunks(key) WHERE key IS NOT NULL;
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(text, tags, tokenize = 'porter unicode61');
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL, injected_tokens INTEGER NOT NULL,
    chunks INTEGER NOT NULL, stored_tokens INTEGER NOT NULL
);
-- Level 1: the append-only raw log. Every non-secret message is kept verbatim, so shrinking never loses a detail.
CREATE TABLE IF NOT EXISTS raw (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL, source TEXT NOT NULL DEFAULT '', text TEXT NOT NULL, chunk_id INTEGER
);
CREATE INDEX IF NOT EXISTS idx_raw_chunk ON raw(chunk_id);
-- A running total of stored tokens, kept by triggers so a request never has to scan every chunk.
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value INTEGER NOT NULL);
CREATE TRIGGER IF NOT EXISTS chunks_tokens_ins AFTER INSERT ON chunks BEGIN
    UPDATE meta SET value = value + (MAX(1, LENGTH(new.text) / 4) + 2) WHERE key = 'stored_tokens';
END;
CREATE TRIGGER IF NOT EXISTS chunks_tokens_del AFTER DELETE ON chunks BEGIN
    UPDATE meta SET value = value - (MAX(1, LENGTH(old.text) / 4) + 2) WHERE key = 'stored_tokens';
END;
CREATE TRIGGER IF NOT EXISTS chunks_tokens_upd AFTER UPDATE OF text ON chunks BEGIN
    UPDATE meta SET value = value + (MAX(1, LENGTH(new.text) / 4) + 2) - (MAX(1, LENGTH(old.text) / 4) + 2)
    WHERE key = 'stored_tokens';
END;
"""

# Columns added after the first release. Older databases are upgraded in place.
MIGRATIONS = (
    ("chunks", "gist", "TEXT"),            # level 3: a very short form, used when the full chunk does not fit
    ("chunks", "raw_id", "INTEGER"),       # link to the raw message this chunk came from
    ("events", "ms", "REAL NOT NULL DEFAULT 0"),  # time spent choosing chunks
)

# Word pruning is OFF by default. S2 tested 2000 (a query word found in more chunks than this is dropped): it cut
# latency at 100k chunks from 41.7 to 14.9 ms with no recall loss, but missed the pre-registered growth rule
# (3.4x from 10k to 100k, limit 3x), so it is not adopted until a follow-up passes. Set `Memory.common_df` to enable.
FLUSH_EVENTS = 25     # buffered usage records are written after this many requests...
FLUSH_SECONDS = 2.0   # ...or this long, whichever comes first
COMMON_TERM_DF = 0
_COMMON_RECHECK_S = 300  # how long a "not common" verdict is trusted

_COST = "(MAX(1, LENGTH(text) / 4) + 2)"  # mirrors est_tokens(text) + 2 (per-line overhead)


def chunk_cost(text: str) -> int:
    return est_tokens(text) + 2


# E14: named settings. "accuracy" loads the 8 best matches plus 2 raw turns on each side (about 1,500 tokens): on LoCoMo with a 7B
# model it scored 63% lenient / 37% strict against 42% / 25% for the 400-token default. Off unless asked for.
PRESETS = {
    "accuracy": {"default_budget": 1700, "max_chunks": 8, "neighbours": 8, "neighbour_radius": 2},
}


class Memory:
    def __init__(self, db_path: Optional[Path | str] = None):
        self.db_path = str(db_path or config.db_path())
        self.ledger = Ledger()
        self.common_df = COMMON_TERM_DF  # 0 switches word pruning off
        self.evidence_rule: Optional[tuple[float, int]] = None  # (info_frac, rare_df); see experiments/e4_abstain
        self.neighbours = 0  # E11 candidate (passed on LoCoMo, not yet on LongMemEval): add the raw turn before/after the top N matches
        self.neighbour_radius = 1  # raw turns taken on each side of a match (the "accuracy" preset uses 2)
        self.default_budget = 0  # 0 = use the rules file budget
        self.max_chunks = 0  # 0 = use the rules file limit
        self.supersede = True  # replace a note when a new one only changes the value at its end (E8c passed)
        self._common_cache: dict[str, tuple[bool, float]] = {}
        self._count_cache: dict[tuple[str, int], tuple[int, float]] = {}
        self.defer_writes = True  # batch usage counters and event rows instead of committing on every request
        self._lock = threading.Lock()
        self._pending_uses: dict[int, int] = {}
        self._pending_last_used: dict[int, float] = {}
        self._pending_events: list[tuple] = []
        self._pending_since: Optional[float] = None
        self.apply_preset(os.environ.get("PMG_PRESET") or None)

    def apply_preset(self, name: Optional[str]) -> None:
        """Switch a named setting on (see PRESETS), or back to the defaults with None. Unknown names raise ValueError."""
        if name is not None and name not in PRESETS:
            raise ValueError(f"unknown preset {name!r}; choose one of {sorted(PRESETS)}")
        spec = PRESETS.get(name or "", {})
        self.default_budget = spec.get("default_budget", 0)
        self.max_chunks = spec.get("max_chunks", 0)
        self.neighbours = spec.get("neighbours", 0)
        self.neighbour_radius = spec.get("neighbour_radius", 1)
        ref = weakref.ref(self)
        atexit.register(lambda: ref() and ref()._flush_quietly())
        with self._db() as c:
            c.executescript(SCHEMA)
            for key in ("echo_measured", "echo_echoed", "echo_requests"):
                c.execute("INSERT OR IGNORE INTO meta (key, value) VALUES (?, 0)", (key,))
            if c.execute("SELECT 1 FROM meta WHERE key = 'stored_tokens'").fetchone() is None:
                c.execute(f"INSERT INTO meta (key, value) SELECT 'stored_tokens', COALESCE(SUM({_COST}), 0) FROM chunks")
            for table, column, decl in MIGRATIONS:
                if column not in {r["name"] for r in c.execute(f"PRAGMA table_info({table})")}:
                    c.execute(f"ALTER TABLE {table} ADD COLUMN {column} {decl}")

    @contextlib.contextmanager
    def _db(self):
        """Open, commit on success, roll back on error, and always close."""
        c = sqlite3.connect(self.db_path, timeout=10)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        try:
            with c:
                yield c
        finally:
            c.close()

    # ------------------------------------------------------------------ writing
    def add(self, kind: str, text: str, tags: str = "", importance: int = 3, key: Optional[str] = None,
            raw_id: Optional[int] = None) -> Optional[int]:
        """Store one chunk. Exact duplicates merge; a repeated `key` replaces the older value.

        Returns None, storing nothing, for secrets, text that reads like an instruction to the model, or text that
        is too long to be a note. This guard applies to every way in (CLI, MCP, dashboard, proxy)."""
        text = text.strip()
        if classify.unsafe_reason(text, rules_mod.load()):
            return None
        now, norm = time.time(), normalize(text)
        tags = tags or " ".join(unique_keywords(text, 6))
        gist = make_gist(text)
        with self._db() as c:
            c.execute("BEGIN IMMEDIATE")  # take the write lock first, so the check-then-insert below cannot race
            row = c.execute("SELECT id FROM chunks WHERE norm = ?", (norm,)).fetchone()
            if row:
                c.execute("UPDATE chunks SET updated_at = ? WHERE id = ?", (now, row["id"]))
                return row["id"]
            if key:
                row = c.execute("SELECT id FROM chunks WHERE key = ?", (key,)).fetchone()
                if row:
                    c.execute(
                        "UPDATE chunks SET kind=?, text=?, norm=?, tags=?, importance=?, updated_at=?, gist=?, "
                        "raw_id=COALESCE(?, raw_id) WHERE id=?",
                        (kind, text, norm, tags, importance, now, gist, raw_id, row["id"]))
                    if raw_id:
                        c.execute("UPDATE raw SET chunk_id = ? WHERE id = ?", (row["id"], raw_id))
                    c.execute("DELETE FROM chunks_fts WHERE rowid = ?", (row["id"],))
                    c.execute("INSERT INTO chunks_fts(rowid, text, tags) VALUES (?,?,?)", (row["id"], text, tags))
                    return row["id"]
            if not key and self.supersede:
                older = self._superseded(c, kind, text)
                if older:
                    c.execute("UPDATE chunks SET text=?, norm=?, tags=?, importance=?, updated_at=?, gist=?, "
                              "raw_id=COALESCE(?, raw_id) WHERE id=?", (text, norm, tags, importance, now, gist, raw_id, older))
                    c.execute("DELETE FROM chunks_fts WHERE rowid = ?", (older,))
                    c.execute("INSERT INTO chunks_fts(rowid, text, tags) VALUES (?,?,?)", (older, text, tags))
                    if raw_id:
                        c.execute("UPDATE raw SET chunk_id = ? WHERE id = ?", (older, raw_id))
                    return older
            cur = c.execute(
                "INSERT INTO chunks (kind,text,norm,tags,key,importance,created_at,updated_at,gist,raw_id) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)", (kind, text, norm, tags, key, importance, now, now, gist, raw_id))
            c.execute("INSERT INTO chunks_fts(rowid, text, tags) VALUES (?,?,?)", (cur.lastrowid, text, tags))
            if raw_id:
                c.execute("UPDATE raw SET chunk_id = ? WHERE id = ?", (cur.lastrowid, raw_id))
            return cur.lastrowid

    def log_raw(self, text: str, source: str = "") -> Optional[int]:
        """Append a message to the raw log, unless it looks like a secret. Returns the raw id."""
        text = text.strip()
        if not text or classify.contains_secret(text, rules_mod.load()):
            return None
        with self._db() as c:
            return c.execute("INSERT INTO raw (ts, source, text) VALUES (?,?,?)",
                             (time.time(), source, text)).lastrowid

    def ingest(self, text: str, complete: Optional[Completer] = None, source: str = "") -> Optional[int]:
        """Log a message verbatim, then keep a chunk of it if it is worth remembering.

        Returns the chunk id, or None when nothing durable was found (the raw message is still in the log)."""
        raw_id = self.log_raw(text, source)
        verdict = classify.classify(text, rules_mod.load(), complete)
        if not verdict.get("store"):
            return None
        return self.add(verdict["kind"], verdict["text"], verdict["tags"], verdict["importance"], verdict["key"],
                        raw_id=raw_id)

    def expand(self, chunk_id: int) -> Optional[dict]:
        """Return a chunk with every raw message that produced it (newest first). Nothing is summarised."""
        with self._db() as c:
            row = c.execute("SELECT id, kind, text, key, created_at, updated_at FROM chunks WHERE id = ?",
                            (chunk_id,)).fetchone()
            if not row:
                return None
            raws = [dict(r) for r in c.execute(
                "SELECT id, ts, source, text FROM raw WHERE chunk_id = ? ORDER BY id DESC", (chunk_id,))]
        return {**dict(row), "raw": raws}

    def forget(self, chunk_id: int) -> bool:
        with self._db() as c:
            removed = c.execute("DELETE FROM chunks WHERE id = ?", (chunk_id,)).rowcount
            c.execute("DELETE FROM chunks_fts WHERE rowid = ?", (chunk_id,))
            c.execute("DELETE FROM raw WHERE chunk_id = ?", (chunk_id,))  # forgetting means forgetting the source too
        return removed > 0

    # ------------------------------------------------------------------ reading
    def list(self, limit: int = 200, kind: Optional[str] = None, q: Optional[str] = None) -> list[dict]:
        self.flush()
        sql, args = "SELECT id, kind, text, tags, key, importance, uses, created_at, updated_at FROM chunks", []
        where = []
        if kind:
            where.append("kind = ?"); args.append(kind)
        if q:
            where.append("(text LIKE ? OR tags LIKE ?)"); args += [f"%{q}%", f"%{q}%"]
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY updated_at DESC LIMIT ?"
        with self._db() as c:
            return [dict(r) for r in c.execute(sql, [*args, limit])]

    def retrieve(self, query: str, budget_tokens: int = 0, log: bool = True) -> dict:
        """Choose the chunks to inject for `query`, inside a token budget.

        Order: always-load kinds (standing instructions) first, up to their share of the budget; then
        BM25 matches, weighted by kind weight, importance and recency decay.
        """
        started = time.perf_counter()
        rules = rules_mod.load()
        budget = budget_tokens or self.default_budget or rules["budget_tokens"]
        max_chunks = self.max_chunks or rules["max_chunks"]
        always_cap = int(budget * rules["always_load_share"])
        now, picked, used = time.time(), [], 0
        with self._db() as c:
            always = [k for k, spec in rules["kinds"].items() if spec.get("always_load")]
            if always:
                marks = ",".join("?" * len(always))
                for r in c.execute(
                        f"SELECT * FROM chunks WHERE kind IN ({marks}) ORDER BY importance DESC, updated_at DESC", always):
                    cost = chunk_cost(r["text"])
                    if used + cost <= always_cap and len(picked) < max_chunks:
                        picked.append({**dict(r), "score": None, "tokens": cost, "why": "always"}); used += cost
            words = unique_keywords(query)
            if words and self.common_df:
                with self.ledger.stage("retrieve.prune") as st:
                    words = self._drop_common_words(c, words)
                    st["ops"] = len(words)
            evidence = None
            if words and self.evidence_rule:
                info_frac, rare_df = self.evidence_rule
                seq = c.execute("SELECT seq FROM sqlite_sequence WHERE name = 'chunks'").fetchone()
                cap = max(rare_df, int(info_frac * (seq[0] if seq else 0)))
                counts = {w: self._word_count(c, w, cap + 1) for w in words}
                informative = [w for w in words if counts[w] <= cap]
                evidence = (informative, {w for w in informative if counts[w] <= rare_df})
                if not informative:
                    words = []
            if words:
                match = " OR ".join(f'"{w}"' for w in words)
                have = {p["id"] for p in picked}
                with self.ledger.stage("retrieve.search") as st:
                    rows = c.execute(
                        "SELECT c.*, -bm25(chunks_fts) AS s FROM chunks_fts JOIN chunks c ON c.id = chunks_fts.rowid "
                        "WHERE chunks_fts MATCH ? ORDER BY s DESC LIMIT 30", (match,)).fetchall()
                    st["ops"] = len(rows)
                scored = []
                for r in rows:
                    if r["id"] in have:
                        continue
                    if evidence and not self._has_evidence(r["text"], *evidence):
                        continue
                    spec = rules["kinds"].get(r["kind"], {})
                    half_life = spec.get("half_life_days")
                    decay = 0.5 ** (((now - r["updated_at"]) / 86400) / half_life) if half_life else 1.0
                    score = r["s"] * spec.get("weight", 1.0) * decay * (1 + 0.1 * r["importance"])
                    scored.append((score, dict(r)))
                for score, r in sorted(scored, key=lambda x: -x[0]):
                    if len(picked) >= max_chunks:
                        break
                    cost = chunk_cost(r["text"])
                    if used + cost <= budget:
                        picked.append({**r, "score": round(score, 3), "tokens": cost, "why": "match", "level": "full"})
                        used += cost
                        continue
                    if r.get("gist"):  # does not fit in full: keep the idea in a few words instead of dropping it
                        short = f"{r['gist']} (#{r['id']} short)"
                        gist_cost = chunk_cost(short)
                        if gist_cost < cost and used + gist_cost <= budget:
                            picked.append({**r, "text": short, "score": round(score, 3), "tokens": gist_cost,
                                           "why": "match", "level": "gist"})
                            used += gist_cost
            ids = [p["id"] for p in picked]  # chunks only: neighbours are added after this line
            if ids and not self.defer_writes:
                c.execute(f"UPDATE chunks SET uses = uses + 1, last_used = ? WHERE id IN ({','.join('?' * len(ids))})",
                          [now, *ids])
            if self.neighbours:
                used = self._add_neighbours(c, picked, used, budget, rules)
            stored = c.execute("SELECT value FROM meta WHERE key = 'stored_tokens'").fetchone()[0] if log else 0
            elapsed_ms = (time.perf_counter() - started) * 1000
            self.ledger.add("retrieve.total", elapsed_ms, tokens=used)
            if log and not self.defer_writes:
                c.execute("INSERT INTO events (ts, injected_tokens, chunks, stored_tokens, ms) VALUES (?,?,?,?,?)",
                          (now, used, len(picked), stored, elapsed_ms))
        if self.defer_writes and (ids or log):
            self._buffer_usage(ids, now, (now, used, len(picked), stored, elapsed_ms) if log else None)
        return {"chunks": picked, "tokens": used, "budget": budget, "text": format_chunks(picked)}

    def _add_neighbours(self, c, picked: list, used: int, budget: int, rules: dict) -> int:
        """E11: for the best `self.neighbours` matches, add the raw message just before and after (same source).

        They come from the raw log, so they pass the same safety check as a new memory and the same budget as
        everything else. They carry why='neighbour' and no chunk id, so no usage counters are written for them."""
        hits = [p for p in picked if p.get("why") == "match" and p.get("raw_id")][: self.neighbours]
        seen = {p.get("raw_id") for p in picked}
        for hit in hits:
            src = c.execute("SELECT source FROM raw WHERE id = ?", (hit["raw_id"],)).fetchone()
            if not src:
                continue
            for r in c.execute("SELECT id, text FROM raw WHERE id BETWEEN ? AND ? AND source = ? ORDER BY id",
                               (hit["raw_id"] - self.neighbour_radius, hit["raw_id"] + self.neighbour_radius, src["source"])):
                if r["id"] in seen or classify.unsafe_reason(r["text"], rules):
                    continue
                cost = chunk_cost(r["text"])
                if used + cost > budget:
                    continue
                picked.append({"id": None, "kind": "neighbour", "text": r["text"], "score": None, "tokens": cost,
                               "why": "neighbour", "raw_id": r["id"]})
                seen.add(r["id"]); used += cost
        return used

    def note_echo(self, measured_tokens: int, echoed_tokens: int) -> None:
        """Add one reply to the running estimate of how much loaded memory was echoed (see pmg.waste)."""
        if measured_tokens <= 0:
            return
        with self._db() as c:
            c.execute("UPDATE meta SET value = value + ? WHERE key = 'echo_measured'", (measured_tokens,))
            c.execute("UPDATE meta SET value = value + ? WHERE key = 'echo_echoed'", (echoed_tokens,))
            c.execute("UPDATE meta SET value = value + 1 WHERE key = 'echo_requests'")

    def _superseded(self, c, kind: str, text: str) -> Optional[int]:
        """The id of an existing note of the same kind that `text` replaces, if any (cheap check, no LLM)."""
        words = unique_keywords(text)
        if not words:
            return None
        match = " OR ".join(f'"{w}"' for w in words)
        for r in c.execute(
                "SELECT c.id, c.text, c.kind FROM chunks_fts JOIN chunks c ON c.id = chunks_fts.rowid "
                "WHERE chunks_fts MATCH ? ORDER BY bm25(chunks_fts) LIMIT 5", (match,)):
            if r["kind"] == kind and replaces(text, r["text"]):
                return r["id"]
        return None

    def _buffer_usage(self, ids: list[int], now: float, event: Optional[tuple]) -> None:
        """Remember usage counters and the event row, and write them in a batch instead of one commit per request."""
        with self._lock:
            for i in ids:
                self._pending_uses[i] = self._pending_uses.get(i, 0) + 1
                self._pending_last_used[i] = now
            if event:
                self._pending_events.append(event)
            if self._pending_since is None:
                self._pending_since = now
            due = len(self._pending_events) >= FLUSH_EVENTS or now - self._pending_since >= FLUSH_SECONDS
        if due:
            self.flush()

    def flush(self) -> None:
        """Write buffered usage counters and events now."""
        with self._lock:
            uses, last, events = self._pending_uses, self._pending_last_used, self._pending_events
            self._pending_uses, self._pending_last_used, self._pending_events, self._pending_since = {}, {}, [], None
        if not uses and not events:
            return
        with self._db() as c:
            c.executemany("UPDATE chunks SET uses = uses + ?, last_used = ? WHERE id = ?",
                          [(n, last[i], i) for i, n in uses.items()])
            c.executemany("INSERT INTO events (ts, injected_tokens, chunks, stored_tokens, ms) VALUES (?,?,?,?,?)", events)

    def _flush_quietly(self) -> None:
        try:
            self.flush()
        except Exception:  # the data directory may be gone at exit; these are statistics only
            pass

    def candidates(self, query: str, limit: int = 50) -> list[tuple[int, str, float]]:
        """Plain keyword matches for a query, best first: (chunk id, text, BM25 score). No budget, no rules."""
        words = unique_keywords(query)
        if not words:
            return []
        match = " OR ".join(f'"{w}"' for w in words)
        with self._db() as c:
            rows = c.execute(
                "SELECT c.id, c.text, -bm25(chunks_fts) AS s FROM chunks_fts JOIN chunks c ON c.id = chunks_fts.rowid "
                "WHERE chunks_fts MATCH ? ORDER BY s DESC LIMIT ?", (match, limit)).fetchall()
        return [(r["id"], r["text"], r["s"]) for r in rows]

    def _word_count(self, c, word: str, cap: int) -> int:
        """How many chunks contain `word`, counted only up to `cap` (cached, so the cost stays bounded)."""
        hit = self._count_cache.get((word, cap))
        now = time.time()
        if hit is None or now - hit[1] > _COMMON_RECHECK_S:
            n = c.execute("SELECT COUNT(*) FROM (SELECT rowid FROM chunks_fts WHERE chunks_fts MATCH ? LIMIT ?)",
                          (f'"{word}"', cap)).fetchone()[0]
            hit = (n, now)
            self._count_cache[(word, cap)] = hit
        return hit[0]

    @staticmethod
    def _has_evidence(text: str, informative: list[str], rare: set[str]) -> bool:
        """At least 2 distinct informative query words, or 1 rare one, appear in the chunk."""
        tokens = set(re.findall(r"[a-z0-9]+", text.lower()))
        matched = [w for w in informative if w in tokens or any(t.startswith(w) or w.startswith(t) for t in tokens if len(t) >= 3 and len(w) >= 3)]
        return len(matched) >= 2 or any(w in rare for w in matched)

    def _drop_common_words(self, c, words: list[str]) -> list[str]:
        """Keep only words that help find something. A word in more than `common_df` chunks is dropped.

        The count stops at common_df + 1, so checking costs about the same however large the store is."""
        now, kept = time.time(), []
        for w in words:
            hit = self._common_cache.get(w)
            if hit is None or (not hit[0] and now - hit[1] > _COMMON_RECHECK_S):
                n = c.execute("SELECT COUNT(*) FROM (SELECT rowid FROM chunks_fts WHERE chunks_fts MATCH ? LIMIT ?)",
                              (f'"{w}"', self.common_df + 1)).fetchone()[0]
                hit = (n > self.common_df, now)
                self._common_cache[w] = hit
            if not hit[0]:
                kept.append(w)
        return kept

    def stats(self) -> dict:
        """Counts, stored size, and how much smaller the injected memory is than loading everything."""
        self.flush()
        with self._db() as c:
            total = c.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
            stored = c.execute(f"SELECT COALESCE(SUM({_COST}), 0) FROM chunks").fetchone()[0]
            kinds = {r["kind"]: r["n"] for r in c.execute("SELECT kind, COUNT(*) n FROM chunks GROUP BY kind")}
            recent = c.execute(
                "SELECT injected_tokens, stored_tokens, ms FROM events ORDER BY id DESC LIMIT 200").fetchall()
            requests = c.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            raw_messages = c.execute("SELECT COUNT(*) FROM raw").fetchone()[0]
            echo = {r["key"]: r["value"] for r in c.execute("SELECT key, value FROM meta WHERE key LIKE 'echo_%'")}
        injected = sum(r["injected_tokens"] for r in recent)
        baseline = sum(r["stored_tokens"] for r in recent)
        saved = round(100 * (1 - injected / baseline), 1) if baseline > 0 else None
        return {
            "chunks": total, "stored_tokens": stored, "kinds": kinds, "requests": requests,
            "avg_injected_tokens": round(injected / len(recent), 1) if recent else None,
            "saved_percent": saved, "raw_messages": raw_messages,
            "echo_percent": round(100 * echo["echo_echoed"] / echo["echo_measured"], 1) if echo.get("echo_measured") else None,
            "echo_requests": echo.get("echo_requests", 0),
            "median_ms": round(sorted(r["ms"] for r in recent)[len(recent) // 2], 2) if recent else None,
        }

    # ------------------------------------------------------------------ tuning
    def propose_rules(self, complete: Completer) -> dict:
        """Ask the model for better numeric settings. Output is validated and clamped; nothing is applied here."""
        current = {k: v for k, v in rules_mod.load().items() if k in rules_mod.LIMITS}
        with self._db() as c:
            per_kind = [dict(r) for r in c.execute(
                "SELECT kind, COUNT(*) n, ROUND(AVG(uses),2) avg_uses, ROUND(AVG(LENGTH(text)),1) avg_len "
                "FROM chunks GROUP BY kind")]
        limits = ", ".join(f"{k} {lo}-{hi}" for k, (lo, hi) in rules_mod.LIMITS.items())
        raw = complete(
            f"You tune a memory layer. Current settings: {json.dumps(current)}. Per-kind stats: {json.dumps(per_kind)}. "
            f"Goal: fewest tokens injected per request while keeping useful chunks. Reply ONLY with JSON containing "
            f"any of these keys you want to change ({limits}) plus a 'why' string.")
        data = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))
        out = {}
        for key, (lo, hi) in rules_mod.LIMITS.items():
            v = data.get(key)
            if isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi:
                out[key] = v
        out["why"] = str(data.get("why", ""))[:300]
        return out


def format_chunks(chunks: list[dict]) -> str:
    """Render chosen chunks as one compact block for a system message."""
    if not chunks:
        return ""
    behavior = [c["text"] for c in chunks if c["kind"] == "behavior"]
    rest = [c["text"] for c in chunks if c["kind"] != "behavior"]
    one_line = lambda t: " ".join(t.split())  # a note can never start a new line, so it cannot forge a section
    parts = []
    if behavior:
        parts.append("Follow:\n" + "\n".join(f"- {one_line(t)}" for t in behavior))
    if rest:
        parts.append("Known about the user:\n" + "\n".join(f"- {one_line(t)}" for t in rest))
    return "\n".join(parts)
