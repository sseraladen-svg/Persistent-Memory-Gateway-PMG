# E12: which retrieval setting gives the best answer accuracy per token? (pre-registered 2026-12-22)

Written before any run. Rules are not edited after results arrive; any later note goes in "Outcome notes".

## Why
E5/E6/E11 measured retrieval recall only. Recall caps accuracy, and PMG's product policy finds 56% (LoCoMo) of the needed
messages. Published work (see Research below) says a cheap BM25 retrieval can match or beat full context, but also that
scores swing by double digits with the judge and the answering model, so only our own run on one setup counts.

## Research read before registering
- Retention study (preprints.org 202608.1369, 7 methods, Llama 4 Scout 17B, LLM judge): on LoCoMo (n=160) BM25 retrieval
  39.4% vs full context 30.6% at about 5% of the cost; the gap is not significant (p=0.09). On LongMemEval temporal/multi-session
  questions BM25 trails full context (42.9% vs 53.1%, p=0.004). So retrieval is not a free win on every question type.
- arXiv 2603.04814: the same LoCoMo questions score 57.7% (Mem0 memory) to 92.9% (long-context GPT-5-mini) with a
  lenient judge ("be generous"); the answer model alone moves long-context accuracy by about 11 points. Scores from
  different judges and models are not comparable.
- Consequence: report our strict score (containment or word-overlap F1 >= 0.5) as the main number; add a model-judge score as
  a second, clearly labelled number, with the model judging itself (self-preference bias, disclosed).

## Conditions (all on the same questions, same answering model)
`product (budget 400)`, `cutoff 0.5` (existing), plus new: `top-3 +-1` (best 3 hits and the message before and after each;
E11 loaded 297 tokens at recall 0.650 on LoCoMo) and `top-10` (plain). `full history` is the validity check.

## Valid run
At least 100 questions (`--stride` spreads them over all conversations), a model that answers, and `full history` strict
accuracy >= 0.30 (otherwise the model is too weak and the run is INVALID, as in E7). Fewer than 15 questions: no verdict.

## Pass/fail rules
1. A new condition is ADOPTED as the product default only if its strict accuracy is at least 0.05 above `product (budget 400)`
   AND its mean prompt tokens are at most 800.
2. The "62%" goal is met only if some PMG condition has strict accuracy >= 0.62 on a valid run. Judge accuracy alone does not
   meet it; it is reported next to it. If it is not met, the README says so.
3. Report every condition, including losses. Do not pick the best condition after the fact: the one claimed in the README is the
   one named in rule 1 or the product default.

## Not tested here (cost): LLM question expansion (one extra call per question), LLM-written chunk summaries at ingestion.
Both are candidates for E13 if rule 2 fails.

## Outcome notes
Run 1 (GitHub run 50963706993, 2026-12-22): qwen2.5:7b-instruct on a CPU runner, LoCoMo, stride 19, judge on. Only **81** questions
had gold answers in the sample (rule: at least 100), so this is INCONCLUSIVE under the pre-set rule, not a formal pass or fail.
Strict accuracy / mean prompt tokens / self-judge: no memory 0.000 / 60 / 0.000; cutoff 0.5 0.296 / 364 / 0.407; product (budget 400)
0.333 / 266 / 0.383; top-3 +-1 0.383 / 345 / 0.432; top-10 0.321 / 403 / 0.383. Validity floor met (best is 0.38 above no memory; no
empty-reply warning). Rule 1: top-3 +-1 beats product by 4 of 81 questions (0.049), just under the 0.05 bar, so NOT adopted.
Rule 2: no condition came near 0.62 (best strict 0.383, judge 0.432); not met. With n = 81 the 95% interval on 0.383 is roughly
0.28 to 0.49, so 0.62 is out of reach for this model and these settings. This says nothing about a stronger answering model.
The detail file (which questions had the needed message loaded) could not be downloaded from the sandbox, so the split between
retrieval misses and model misses is still unknown.

## Amendment 1 (2026-12-22, written BEFORE the first run)
No API key is available, so the run uses a free open model (qwen2.5:7b-instruct via Ollama) on a GitHub CPU runner. Passing the
whole 12,000-token history to a CPU model for each question is not practical, so `full history` is NOT run on that runner. The
validity check becomes: fewer than 20% empty replies AND the best condition's strict accuracy is at least 0.10 above `no memory`
(a floor run without any memory). All other rules (100 questions, strict score is the main number, rule 1 adoption, rule 2 for
62%) are unchanged. A 7B model is weaker than the API models used in published scores, so a miss on 0.62 would say nothing
about whether a stronger answering model reaches it; the README will say which model produced the number.
