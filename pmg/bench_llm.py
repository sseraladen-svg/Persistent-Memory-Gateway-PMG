"""`pmg bench-llm`: does the model still answer correctly with PMG's memory, and what does that cost?

For each question, a real model answers under five conditions: no memory, the whole history (cut to the most recent
`max_history_tokens`), PMG's relative cutoff (0.5), PMG's product policy, and PMG's cutoff with every chunk reduced to
its short form. An answer is correct if the expected answer appears in it (or word overlap F1 >= 0.5).

It also checks the waste estimate (pmg.waste) against ground truth: for chunks the cutoff policy loaded, how often does
"echoed in the reply" agree with "was actually needed"?
"""
from __future__ import annotations

import os
import sys
import re
import statistics
import tempfile

from . import bench, waste
from .store import chunk_cost
from .textutil import est_tokens, make_gist

CONDITIONS = ("no memory", "full history", "cutoff 0.5", "product (budget 400)", "cutoff 0.5, short forms", "top-3 +-1", "top-10",
              "accuracy preset")
JUDGE_PROMPT = ("Question: {question}\nExpected answer: {gold}\nModel answer: {reply}\n"
                "Is the model answer correct, meaning it gives the same fact as the expected answer? Reply with one word: yes or no.")
PROMPT = ("Answer the question in one short sentence, using only the memory below when it helps. A date in square brackets "
          "is when that message was sent. If the memory does not contain the answer, say you do not know.\n\nMemory:\n{memory}\n\nQuestion: {question}\nAnswer:")


def _norm(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", s.lower())


_STOP = frozenset("the a an of to in on at and or is are was were be been it its that this for with as by from he she they his her their".split())


def _lenient_words(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in _STOP:
            continue
        for suf in ("ing", "ed", "es", "s", "ment", "ly"):
            if w.endswith(suf) and len(w) - len(suf) >= 4:
                w = w[: -len(suf)]
                break
        if len(w) >= 5 and w.endswith("e"):
            w = w[:-1]
        out.append(w)
    return out


def is_correct_lenient(reply: str, answers: list[str]) -> bool:
    """E14: at least half of the gold answer's words (endings stripped) appear in the reply, and every number in it does."""
    have = set(_lenient_words(reply))
    for a in answers:
        gold = _lenient_words(a)
        if gold and all(w in have for w in gold if w.isdigit()) and sum(w in have for w in gold) / len(gold) >= 0.5:
            return True
    return False


def is_correct(reply: str, answers: list[str]) -> bool:
    rep, rep_set = " ".join(_norm(reply)), set(_norm(reply))
    for a in answers:
        toks = _norm(a)
        if not toks:
            continue
        if " ".join(toks) in rep:
            return True
        common = len(rep_set & set(toks))
        if common:
            p, r = common / max(1, len(rep_set)), common / len(toks)
            if 2 * p * r / (p + r) >= 0.5:
                return True
    return False


def _memory_block(lines: list[str]) -> str:
    return "\n".join(f"- {' '.join(t.split())}" for t in lines) or "(nothing)"


def run(cases: list[dict], complete, limit: int = 30, max_history_tokens: int = 12000, conditions=None, stride: int = 1,
        judge: bool = False, shard: tuple[int, int] = (0, 1), embedder=None) -> dict:
    extra = [c for c in (conditions or ()) if c not in CONDITIONS and re.fullmatch(r"(top-\d+ \+-\d+|embedding top-\d+)", c)]
    acc = {c: {"correct": [], "lenient": [], "judged": [], "prompt_tokens": []} for c in (*CONDITIONS, *extra)}
    echo_pairs, asked, empty, calls, seen, details = [], 0, 0, 0, 0, []
    pick = bench.POLICIES["cutoff 0.5"]
    for case in cases:
        messages = case["messages"]
        with tempfile.TemporaryDirectory(prefix="pmg-benchllm-") as d:
            saved = os.environ.get("PMG_DATA")
            try:
                m = bench._build_store(messages, d)
                vectors = embedder(messages) if embedder and any(c.startswith("embedding") for c in extra) else None
                for q in case["questions"]:
                    if asked >= limit or not q.get("answers"):
                        continue
                    seen += 1
                    if (seen - 1) % max(1, stride):
                        continue  # take every stride-th question, so a small sample covers every conversation
                    picked = (seen - 1) // max(1, stride)
                    if picked % shard[1] != shard[0]:
                        continue  # E14: this machine takes only its share of the sample (shard i of n)
                    asked += 1
                    print(f"question {asked}/{limit}", file=sys.stderr, flush=True)
                    if asked > 1 and (asked - 1) % 5 == 0:  # running totals survive a cancelled run
                        print("partial " + str(asked - 1) + " questions: " + "; ".join(
                            f"{c} strict {sum(a['correct'])}/{len(a['correct'])} lenient {sum(a['lenient'])} judged {sum(a['judged'])}"
                            for c, a in acc.items() if a["correct"]), file=sys.stderr, flush=True)
                    cands = m.candidates(q["q"], bench.POOL)
                    chosen = pick(cands)
                    history, used = [], 0
                    for text in reversed(messages):
                        if used + chunk_cost(text) > max_history_tokens:
                            break
                        history.append(text); used += chunk_cost(text)
                    product = m.retrieve(q["q"], log=False)
                    texts_by_id = {i + 1: t for i, t in enumerate(messages)}
                    win_ids = sorted({j for c in cands[:3] for j in (c[0] - 1, c[0], c[0] + 1) if j in texts_by_id})
                    memory = {
                        "no memory": [],
                        "full history": list(reversed(history)),
                        "cutoff 0.5": [c[1] for c in chosen],
                        "product (budget 400)": [c["text"] for c in product["chunks"]],
                        "cutoff 0.5, short forms": [make_gist(c[1]) or c[1] for c in chosen],
                        "top-3 +-1": [texts_by_id[i] for i in win_ids],
                        "top-10": [c[1] for c in cands[:10]],
                    }
                    reply_for_echo = ""
                    needed_ids = {n + 1 for n in q.get("needed", [])}
                    loaded_ids = {
                        "full history": set(range(len(messages) - len(history) + 1, len(messages) + 1)),
                        "cutoff 0.5": {c[0] for c in chosen}, "cutoff 0.5, short forms": {c[0] for c in chosen},
                        "product (budget 400)": {c["id"] for c in product["chunks"]}, "no memory": set(),
                        "top-3 +-1": set(win_ids), "top-10": {c[0] for c in cands[:10]}}
                    m.apply_preset("accuracy")  # E15: the product's own accuracy setting, through the real retrieval path
                    preset = m.retrieve(q["q"], log=False)
                    m.apply_preset(None)
                    memory["accuracy preset"] = [c["text"] for c in preset["chunks"]]
                    loaded_ids["accuracy preset"] = {c["raw_id"] for c in preset["chunks"] if c.get("raw_id")}
                    order = None
                    for c in extra:
                        if c.startswith("embedding"):  # E15: the usual embedding-search baseline (plain top-K by cosine similarity)
                            if vectors is None:
                                continue
                            if order is None:
                                order = (vectors @ embedder([q["q"]])[0]).argsort()[::-1]
                            k = int(re.findall(r"\d+", c)[0])
                            ids = [int(i) + 1 for i in order[:k]]
                            memory[c] = [texts_by_id[i] for i in ids]; loaded_ids[c] = set(ids)
                            continue
                        k, r = map(int, re.findall(r"\d+", c))
                        ids = sorted({j for h in cands[:k] for j in range(h[0] - r, h[0] + r + 1) if j in texts_by_id})
                        memory[c] = [texts_by_id[i] for i in ids]; loaded_ids[c] = set(ids)
                    detail = {"question": q["q"], "gold": q["answers"][:2], "conditions": {}}
                    details.append(detail)
                    for cond, lines in memory.items():
                        if conditions and cond not in conditions:
                            continue  # fewer calls per question (useful on rate-limited free keys)
                        prompt = PROMPT.format(memory=_memory_block(lines), question=q["q"])
                        reply = complete(prompt) or ""
                        calls += 1; empty += not reply.strip()
                        acc[cond]["correct"].append(is_correct(reply, q["answers"]))
                        acc[cond]["lenient"].append(is_correct_lenient(reply, q["answers"]))
                        acc[cond]["prompt_tokens"].append(est_tokens(prompt))
                        if judge:
                            verdict = complete(JUDGE_PROMPT.format(question=q["q"], gold=q["answers"][0], reply=reply[:400])) or ""
                            calls += 1
                            acc[cond]["judged"].append(verdict.strip().lower().startswith("yes"))
                        detail["conditions"][cond] = {
                            "correct": acc[cond]["correct"][-1], "lenient": acc[cond]["lenient"][-1], "reply": " ".join(reply.split())[:200],
                            "needed_message_loaded": (bool(needed_ids) and needed_ids <= loaded_ids[cond])}
                        if cond == "cutoff 0.5":
                            reply_for_echo = reply
                    needed = {n + 1 for n in q.get("needed", [])}
                    for cid, text, _ in (chosen if not conditions or "cutoff 0.5" in conditions else []):  # the echo check needs the cutoff reply
                        e, t = waste.echoed_tokens([{"text": text, "tokens": chunk_cost(text), "why": "match"}], reply_for_echo)
                        echo_pairs.append((e > 0, cid in needed))
            finally:
                if saved is None:
                    os.environ.pop("PMG_DATA", None)
                else:
                    os.environ["PMG_DATA"] = saved
        if asked >= limit:
            break
    rows = [{"condition": c, "accuracy": statistics.mean(a["correct"]), "mean_prompt_tokens": statistics.mean(a["prompt_tokens"]),
             "judge_accuracy": statistics.mean(a["judged"]) if a["judged"] else None,
             "lenient_accuracy": statistics.mean(a["lenient"])}
            for c, a in acc.items() if a["correct"]]
    tp = sum(e and n for e, n in echo_pairs); fp = sum(e and not n for e, n in echo_pairs)
    fn = sum((not e) and n for e, n in echo_pairs); tn = sum((not e) and (not n) for e, n in echo_pairs)
    return {"questions": asked, "rows": rows, "empty_replies": empty, "calls": calls, "details": details,
            "echo_check": {"loaded_chunks": len(echo_pairs), "echoed_and_needed": tp, "echoed_not_needed": fp,
                           "needed_not_echoed": fn, "neither": tn,
                           "agreement": (tp + tn) / len(echo_pairs) if echo_pairs else None}}


def format_report(rep: dict) -> str:
    judged = any(r.get("judge_accuracy") is not None for r in rep["rows"])
    out = [f"{rep['questions']} questions answered under each condition.", "",
           f"{'condition':<28}{'accuracy':>10}{'prompt tokens':>16}{'lenient':>10}" + (f"{'judge':>10}" if judged else "")]
    out += [f"{r['condition']:<28}{r['accuracy']:>10.3f}{r['mean_prompt_tokens']:>16.0f}{r['lenient_accuracy']:>10.3f}"
            + (f"{r['judge_accuracy']:>10.3f}" if judged and r.get('judge_accuracy') is not None else "") for r in rep["rows"]]
    e = rep["echo_check"]
    if e["loaded_chunks"]:
        out += ["", f"Waste estimate versus ground truth over {e['loaded_chunks']} loaded chunks (cutoff 0.5): "
                    f"echoed and needed {e['echoed_and_needed']}, echoed but not needed {e['echoed_not_needed']}, "
                    f"needed but not echoed {e['needed_not_echoed']}, neither {e['neither']}; "
                    f"agreement {e['agreement']:.2f}."]
    if rep.get("calls") and rep.get("empty_replies", 0) / rep["calls"] > 0.2:
        out += ["", f"WARNING: {rep['empty_replies']} of {rep['calls']} model replies were empty. The accuracy numbers above "
                    "are not trustworthy; try another model."]
    if rep.get("show_details"):
        out += ["", "Per question (was the needed message loaded? was the reply scored correct? what did the model say?):"]
        for i, d in enumerate(rep.get("details", []), 1):
            out += ["", f"{i}. {d['question']}", f"   gold answer: {d['gold']}"]
            for cond, v in d["conditions"].items():
                out.append(f"   [{cond}] needed message loaded: {'yes' if v['needed_message_loaded'] else 'no'}; "
                           f"correct: {'yes' if v['correct'] else 'no'}; reply: {v['reply']}")
    out += ["", "Accuracy uses answer containment or word-overlap F1 >= 0.5 (strict). Lenient: half of the gold answer's words (endings stripped) and all its numbers appear in the reply. The judge column (if shown) is the answering model "
                "grading itself, which is lenient and biased; treat it as a second number, not the main one."]
    return "\n".join(out)
