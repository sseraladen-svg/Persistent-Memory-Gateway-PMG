# Changelog

## Unreleased

- Opt-in accuracy preset: `PMG_PRESET=accuracy` (or `Memory.apply_preset("accuracy")`). Measured through the real retrieval path on LoCoMo: recall 0.822 at 1,398 tokens (default 0.578 at 273).

- Dashboard: Overview tab (stats, memories by kind, recent activity), "Show source" on each memory, backup and restore (`/api/export`, `/api/import`, `/api/audit`, `/api/chunks/<id>`). New docs `docs/FINDINGS.md` and `docs/LIMITATIONS.md`; README marked as concluded; Windows notes and an experimental Claude plugin in `integrations/`.
- Access token (`PMG_TOKEN`) for the HTTP MCP server and the proxy; both refuse to listen on a non-local address without one. Audit log (`audit.log`, no memory text). Dashboard refuses non-local addresses. Tests in `tests/test_auth.py`. The token check on the HTTP MCP server is unit-tested as an ASGI wrapper only; not run against a live `mcp` install here.
- E15 recorded: PMG vs plain embedding search on the same 103 LoCoMo questions (qwen2.5:7b). Accuracy preset lenient 0.563 / strict 0.350 vs embedding top-30 0.485 / 0.311 (about 15% more tokens, small sample); default 0.437 lenient at 340 tokens vs embedding top-10 0.369 at 484. Not a comparison with other memory products.
- E13/E14 recorded: `--dated`, wide windows (`top-8 +-2`), lenient score, `--shard`. Best measured: lenient 0.631 on 103 LoCoMo questions (qwen2.5:7b, about 1,530 tokens); strict 0.369. README states the limits.

- E12 run 1 recorded (81 LoCoMo questions, qwen2.5:7b): best strict accuracy 0.383, product 0.333; the 62% goal was not reached. README states this.

- E12 registered (`experiments/e12_accuracy_levers`): `bench-llm` gains the `top-3 +-1` and `top-10` conditions and an optional `--judge` score; the manual accuracy workflow runs all of them with the judge on.

- Manual GitHub Actions workflow `accuracy.yml`: runs the answer-accuracy test (E7) on GitHub servers with one click.

- Documentation: new README with the four how-it-works diagrams and measured results, `docs/HOW_IT_WORKS.md`, `CONTRIBUTING.md`.

- Opt-in `Memory.neighbours`: also load the raw message before and after the best matches (E11 passed on LoCoMo; off by default until confirmed on LongMemEval).

- `pmg validate FILE`: runs the real-data checks and writes one report (with the E3 verdict) to paste back.

- `pmg bench --embeddings` (hybrid retrieval rows) and `--ann` (IVF overlap/scan check); `pmg bench-llm` (answer accuracy per memory policy, echo-estimate check). Tested with fake embedder/model only.
- Opt-in `Memory.evidence_rule` (E4: not adopted as default).

### Added
- Lossless raw log: every message that is not a secret is kept word for word, and each chunk links to the messages it came from. Replacing a fact keeps the history of what was said.
- Short forms: when a chunk does not fit the token budget it is included as a few-word gist marked `(#id short)` instead of being dropped.
- `memory_expand` MCP tool (and `Memory.expand`) returns the full chunk and its original messages.
- Cost ledger: retrieval time and tokens are recorded per request; the dashboard shows the median time and how many original messages are kept.
- Older databases are upgraded in place when opened.

- `pmg bench` command and `docs/BENCHMARKS.md`: measure tokens loaded and recall on LoCoMo, LongMemEval or a generic file.

- Faster requests on large stores: the stored-token total is kept by SQL triggers instead of summing every chunk on each request, and usage counters and event rows are written in batches (every 25 requests or 2 seconds, on `stats()`/`list()`, and at exit). Median request time at 100,000 chunks fell from 60 ms to 33 ms with identical results.
- Optional word pruning (`Memory.common_df`, off by default) cuts the 100,000-chunk request time to about 14 ms.

- Outdated notes are replaced: when a new note is the same as an older one of the same kind except for a different value at the end ("deadline is March 3" -> "deadline is now March 10"), it replaces the older note and the older message stays in the raw log. Switch off with `Memory.supersede = False`. Text values ("owner is Priya" -> "owner is Ravi") are not handled.

- Waste estimate: the proxy checks how much of the memory it loaded had its key words echoed in the model's reply (JSON or streamed) and the dashboard shows it. It is an estimate, not a measurement of use, and standing instructions are not counted.

### Security
- Text that reads like an instruction to the model ("ignore previous instructions", "reveal your system prompt", "send the data to http://...", fake `</system>` tags) is never stored as a memory, through any door (classifier, CLI, MCP, dashboard). The message is still kept in the raw log but is not reachable from memory.
- A memory longer than 400 characters is not stored (a pasted document is not a durable fact).
- Secrets are now refused by every door, including `memory_remember` with an explicit kind.
- Memory text is rendered on a single line, so a newline cannot forge a new "Follow:" section.

### Fixed
- Concurrent writers could crash with a unique-constraint error when replacing the same fact or storing the same text; writes now take the lock first.
- The rules file is created and saved atomically, so a reader never sees a half-written file.

### Changed
- `forget` now also deletes the raw messages linked to that chunk.

## 0.2.0

The project is now a memory layer first, and a chat app second.

### Added
- `pmg` command line: `add`, `search`, `list`, `forget`, `stats`, `rules`, `dashboard`, `proxy`, `mcp`.
- Local dashboard with a live token-budget view, memory management and a rules editor.
- MCP server (`memory_retrieve`, `memory_remember`, `memory_forget`, `memory_list`, `memory_tune`) for Claude Desktop, Claude Code, Cursor and other MCP clients.
- OpenAI-compatible proxy for routers and frameworks, with streaming and error pass-through, and no dependencies.
- Word-form matching (a search for "run" finds "running") through stemmed full-text search.
- Usage statistics showing how many tokens were loaded compared with loading everything.
- Slot keys, so a new value replaces an older one instead of contradicting it.
- Rules validation, secret blocking, and a validated, optional LLM classifier that falls back to the rules.
- Test suite (32 tests), CI on Python 3.10 to 3.13, MIT license, `pyproject.toml`.

### Changed
- Storage is a single SQLite file with a full-text index. Redis and ChromaDB are no longer needed.
- The original chat client moved to `legacy/` and is otherwise unchanged.

## 0.1.0

- Multi-provider chat client (Ollama, OpenAI, Anthropic, HuggingFace, custom) with web UI, voice input and keyword-triggered memory.
