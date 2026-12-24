# E14: can a wider window around each keyword hit reach 62% answer accuracy? (pre-registered 2026-12-22)

Written before the E14 retrieval run and before any E14 answer run. Not edited afterwards; results go under "Outcome notes".

## What E13 showed (disclosed context)
E13 (dates and photo captions stored with each message) did not help: product strict accuracy 0.309 vs 0.333 undated, top-3 +-1 0.370 vs
0.383 (81 questions, qwen2.5:7b). Reading its saved replies showed two things. (1) The needed message was loaded in only 49% (product) to 59%
(top-3 +-1) of questions; when it was loaded the model got most answers right. (2) The strict scorer marks right answers wrong when the wording
differs ("Cindy, Laura" vs "Cindy and Laura have written ..."; "excitement" vs "excited"). A post-hoc recompute of the E13 replies with a
lenient scorer gave 0.47 to 0.53 (exploratory, not a result). Retrieval recall is therefore the main lever, and the scorer needs a second,
fairer number.

## Changes under test
1. New policies in `pmg bench`: top-8 +-1, top-10 +-1, top-5 +-2, top-8 +-2 (k hits plus r turns on each side). Run with `--dated`.
2. New metric in `bench-llm`, fixed now and reported beside the strict score and the self-judge score: **lenient** = words of the gold answer
   (lower case, common words removed, trailing endings s/es/ed/ing/ment/ly stripped from words of 4+ letters, then a final "e" dropped from words of 5+ letters; fixed while writing the unit test, before any E14 run) are found in the reply for at
   least half of them, AND every number in the gold answer appears in the reply. Strict stays unchanged.
3. `bench-llm` conditions of the form `top-K +-R` are accepted for any K and R.

## Selection rule (retrieval, all 1981 questions)
Among {product, top-3 +-1, top-5 +-1, top-8 +-1, top-10 +-1, top-5 +-2, top-8 +-2} choose the policy with the fewest mean tokens that has
recall >= 0.80 and mean tokens <= 1500. If none reaches 0.80, choose the highest-recall policy with mean tokens <= 1500 and state that 62% is unlikely.

## Answer test
Chosen policy and `product (budget 400)`, same 81 questions (stride 19), `--dated`, qwen2.5:7b-instruct on the GitHub runner, judge on.
Report strict, lenient and judge for every condition.

## Goal rule
The 62% goal is met on a named metric only if the chosen policy reaches >= 0.62 on that metric on a run of at least 100 answered questions
(stride 15 gives about 102). If the 81-question run shows >= 0.62 on lenient, one confirmation run with stride 15 is done and ITS number is the
one reported. Strict is reported even if lower. The README names the metric, the model and the question count beside any accuracy figure. No
metric, condition or sample is chosen after seeing results beyond this rule.

## Not changed
Model (7B, CPU), prompt wording, judge prompt, stride 19 for the first test, the 400-token product policy as default.

## Outcome notes
Retrieval run (GitHub run 51049233845, LoCoMo, dated, 1981 questions): recall / mean tokens: product 0.578 / 273; top-3 +-1 0.678 / 368;
top-5 +-1 0.730 / 591; top-8 +-1 0.777 / 926; top-10 +-1 0.797 / 1149; top-5 +-2 0.791 / 930; top-8 +-2 0.832 / 1449. Selection rule picks
**top-8 +-2** (the only policy with recall >= 0.80 and <= 1500 tokens; top-10 +-1 missed by 0.003).

Answer run 1 (four shards, GitHub runs 51085766260 / 51085772118 / 51085777053 / 51085781369, 2026-12-22, qwen2.5:7b, dated, stride 19, 81
questions; an earlier unsharded run was cancelled by the user after 2 h 53 min and produced no result). Combined from the shard tables:
product (budget 400): strict 25/81 = 0.309, lenient 39/81 = 0.481, self-judge 34/81 = 0.420, about 330 prompt tokens.
top-8 +-2: strict 34/81 = 0.420, lenient 52/81 = 0.642, self-judge 45/81 = 0.556, about 1470 prompt tokens.
Goal rule: lenient 0.642 >= 0.62, but on 81 questions (< 100), so it is NOT yet a claim. Strict (0.420) and self-judge (0.556) do not reach 0.62.
The confirmation run (stride 15, about 102 questions, a different sample) is launched next; its numbers are the ones to report.

Confirmation run (four shards, GitHub runs 51508443618 / 51508446098 / 51508449120 / 51508452410, 2026-12-24, same model, dated, stride 15,
a different sample, **103 questions**). Combined from the shard tables:
product (budget 400): strict 26/103 = 0.252, lenient 43/103 = 0.417, self-judge 28/103 = 0.272, about 340 prompt tokens.
top-8 +-2: strict 38/103 = 0.369, lenient 65/103 = 0.631, self-judge 50/103 = 0.485, about 1530 prompt tokens.
Goal rule: lenient 0.631 >= 0.62 on 103 questions: MET on the lenient metric. The 95% interval is roughly 0.54 to 0.72, so the true value may be
below 0.62. Strict (0.369) and self-judge (0.485) are NOT >= 0.62. Both runs together (184 questions, two samples): lenient 117/184 = 0.636.
Limits: one small answering model (qwen2.5:7b); lenient was defined after reading E13 replies (disclosed above, fixed before this run); the setting
loads about 1,500 tokens (5.7% of the LoCoMo history), not the 218-token product policy; it is a benchmark policy in `pmg bench`, not yet a product
setting (E12 rule 1 needs <= 800 tokens, so it is not adopted as the default).
