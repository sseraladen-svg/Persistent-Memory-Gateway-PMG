# Findings: what we tested and what we learned

PMG was built by testing each idea against a plain baseline, with the pass/fail rule written before the run.
This page is the plain summary. The full rules, numbers and failed attempts are in [`CLAUDE.md`](../CLAUDE.md)
(experiment log) and in `experiments/*/PROTOCOL.md`.

All numbers are our own runs. They are not published scores and not comparable with other systems' numbers
(different models, different graders, different data).

## The short version

1. **The token saving is real and large.** PMG's default loads 218 tokens on LoCoMo (1.1% of the 20,555-token history)
   and 375 tokens on LongMemEval (0.3% of 124,178 tokens), in under 15 ms.
2. **Finding the right messages is the hard part, not storing them.** With keyword search the default finds 56% (LoCoMo)
   and 68% (LongMemEval) of the messages a question needs.
3. **Most clever ideas did not beat simple ones.** Topology routing, fingerprint search, embeddings, hybrid search and
   a word-count "nothing fits" rule all failed their tests.
4. **Answer accuracy depends on how much you load and how you score it.** With a small open model, the 218-token default
   answered 25% strictly (42% leniently); loading about 1,460 tokens answered 35% strictly (56% leniently).
5. **The 62% goal was met only on a lenient measure, only with a wider (about 1,500-token) setting, only with a small
   model and a small sample.** It is not a proven 62%, and it was not reproduced exactly through the product path
   (56% lenient there).

## New things we found

- **Loading the turns next to a match beats loading more matches on chatty data.** On LoCoMo, "top 3 hits plus one
  message either side" needed 297 tokens for recall 0.65, where plain top-k needed 527 (44% fewer). On LongMemEval the
  same idea failed (turns are long, so neighbours are expensive). It is an opt-in setting (`neighbours`).
- **A cheap rule can replace outdated numbers and dates without a model.** Treating the changed value as a unit and
  requiring an identical sentence before it replaced 95 of 100 updates with 0 wrong replacements (synthetic test). It
  does not handle changed words (a dog renamed Biscuit to Max stays as two memories).
- **A "benefit" can come from comparing against a stronger baseline by mistake.** Our first E3 and E11 verdicts printed
  PASS because the baseline was wrong. Both were caught by reading the numbers, corrected and disclosed. Lesson: check
  recall is equal before calling a token saving a win.
- **Embeddings (one small model) were worse than keywords on LoCoMo at the same tokens.** And fusing the two pulled
  keyword results down. This is one model on one dataset, not a general claim.
- **Speed tests that skipped the real request path understated the cost.** The logged path summed every chunk on each
  request (cost grew with store size). Fixing it (a running total in the database, batched writes) cut latency at 100,000
  chunks from 60 ms to 14 ms. It still grows about 4x from 10,000 to 100,000 chunks.
- **Strict answer scoring marks many correct answers wrong.** Reading saved replies showed the needed message was loaded
  in only 49% to 59% of questions, and when it was loaded the model was right about 75% to 85% of the time. So retrieval
  is the main limit, and the strict score understates answers.
- **PMG beat plain embedding search on the same questions, narrowly.** Same 103 questions, same model: PMG's accuracy
  mode scored 56% lenient / 35% strict at 1,461 tokens against 49% / 31% for embedding search at 1,272 tokens. PMG's
  default (340 tokens) scored 44% / 25% against 37% / 18% for embedding search at 484 tokens. The gaps pass our pre-set
  rules but are inside the uncertainty (about plus or minus 10 points).

## Experiment table

| ID | Question | Result |
|---|---|---|
| E1 | Does topology (clusters / spanning tree) routing cut tokens? | **Failed.** No gain over a relative score cutoff. |
| E2 | Does a SimHash fingerprint cascade match exact search with less compute? | **Failed.** Needed 23% of the store to reach 0.95 overlap, no faster than exact search. |
| S1 | Does lookup time stay flat as the store grows? | **Failed.** 4 / 5.6 / 34 ms at 1k / 10k / 100k chunks. |
| S2 | Does dropping very common query words fix it? | **Failed the growth rule.** Faster (15 ms at 100k) but not flat. Kept opt-in. |
| S3 | Does the real request path stay fast with a running total and batched writes? | **Partly.** 14 ms at 100k (was 60 ms), recall equal, still 4.4x growth. Fixes kept. |
| E8 / E8b / E8c | Can a cheap rule replace outdated values? | E8 and E8b failed. **E8c passed:** 95 of 100, 0 wrong. Adopted for numbers and dates only. |
| E3 | Does a relative score cutoff save tokens vs top-k on LoCoMo? | **Not adopted.** Same curve as top-k (an earlier printed PASS was a wrong baseline). |
| E3b | Same on LongMemEval | 15% to 23% fewer tokens at the middle settings. Mixed with LoCoMo, not proven. |
| E4 | Can a word-count rule decline vague questions? | **Failed.** Vague and short on-topic questions look the same. |
| E5 / E6 | Do embeddings, hybrid search or an IVF index help? | **Failed** on LoCoMo (worse than keyword). The index kept 90% to 96% overlap by scanning 7% to 13%. |
| E11 | Does loading the neighbouring turns help? | **Passed LoCoMo** (34% to 44% fewer tokens), **failed LongMemEval.** Opt-in. |
| E12 | Which setting gives the best answers per token? | Wider windows ahead, but run 1 (81 q) was below the minimum size. |
| E13 | Do session dates and captions in the text help? | **Not adopted.** Recall +0.019 (bar +0.03). Option `--dated`. |
| E14 | Can a wider window reach 62% answer accuracy? | **Met on lenient only** (63%, interval about 54% to 72%). Strict 37%, self-judged 49%. Shipped as opt-in `PMG_PRESET=accuracy`. |
| E15 | Does PMG beat plain embedding search on answers at similar tokens? | **Passed both pre-set rules, narrowly,** inside the uncertainty. Not a comparison with other memory products. |

## How to read the answer-accuracy numbers

Three scores are reported because none of them is perfect:

- **Strict:** the reply must contain the gold answer or share at least half its words. Marks correct paraphrases wrong.
- **Lenient:** at least half the gold answer's words appear (word endings ignored) and every number in it appears.
  Designed after reading earlier replies and fixed before the E14 runs. Can mark partly right answers right.
- **Self-judged:** the answering model grades itself. Biased toward agreeing with itself.

Always quote a score with its name, its token count and the model. Never "63% accuracy" alone.

## What was not tested

- Any model larger than a 7B open model for answering.
- Embedding models other than all-MiniLM-L6-v2.
- Datasets other than LoCoMo and LongMemEval, and real user conversations.
- Other memory products (Mem0, Zep, A-Mem, LangMem) head to head. Their published numbers use different models and
  graders and are not comparable.
- The MCP server inside Claude Desktop, Cursor or ChatGPT on a real machine (see [Limitations](LIMITATIONS.md)).
