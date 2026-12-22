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
(none yet; run with the "Answer accuracy (manual)" workflow)
