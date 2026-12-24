# E15: PMG against the usual embedding-search baseline, same questions, model and grader (pre-registered 2026-12-24)

Written before the run. Not edited afterwards; results go under "Outcome notes".

## Why
The comparison image sets PMG next to Mem0, Zep, A-Mem and LangMem using their own papers' numbers (different models, different graders,
vendor-run), which says little about accuracy. Those systems cannot be run here fairly (they need paid cloud services or many hours of model
calls just to load the conversations). What can be run fairly is PMG against plain embedding search, the retrieval most memory tools build on.

## Conditions (all on the same questions, dated text, same model qwen2.5:7b, same prompt, same three scores)
`no memory`, `product (budget 400)`, `accuracy preset` (the product's own `PMG_PRESET=accuracy` path), `embedding top-10` (about 450 tokens) and
`embedding top-30` (about the same tokens as the preset). Embeddings: sentence-transformers all-MiniLM-L6-v2, plain cosine similarity, no keyword part.
Sample: stride 15, four shards, about 103 questions (the same sample as the E14 confirmation run, so those numbers can be compared directly).

## Rules
1. Report strict, lenient and self-judge for every condition, with the prompt tokens.
2. "PMG accuracy mode is ahead of embedding search at equal tokens" may be said only if its lenient score is at least 0.05 above `embedding top-30`
   AND its strict score is not lower. Otherwise the README says no difference was shown.
3. "PMG default is better value than embedding top-10" may be said only if its lenient score is within 0.05 of `embedding top-10` at fewer tokens.
4. Nothing from this run is described as a comparison with Mem0, Zep, A-Mem or LangMem.

## Outcome notes
Run 2026-12-24, 4 shards (25+26+26+26 = 103 questions, same sample as the E14 confirmation), qwen2.5:7b, dated text. Shard counts summed.

| Condition | Strict | Lenient | Self-judge | Prompt tokens (avg) |
|---|---|---|---|---|
| no memory | 0.010 | 0.000 | 0.000 | 75 |
| product (budget 400) | 0.252 | 0.437 | 0.291 | 340 |
| accuracy preset | 0.350 | 0.563 | 0.427 | 1461 |
| embedding top-10 | 0.184 | 0.369 | 0.291 | 484 |
| embedding top-30 | 0.311 | 0.485 | 0.369 | 1272 |

Rule 2: preset lenient 0.563 vs embedding top-30 0.485 = +0.078 (bar +0.05), strict 0.350 vs 0.311 (not lower): PASSES as written. Caveats: the preset
uses about 15% more tokens (1461 vs 1272), so "equal tokens" is only approximate; n=103, one small model, so the 95% interval on each score is about +-0.10 and
the gap is not statistically established.
Rule 3: product lenient 0.437 vs embedding top-10 0.369 at 340 vs 484 tokens: PASSES (higher score, fewer tokens).
Rule 4 holds: nothing here compares PMG with Mem0, Zep, A-Mem or LangMem.
Also: the real preset path scored 0.563 lenient / 0.350 strict, lower than the benchmark policy top-8 +-2 on the same questions (0.631 / 0.369). 62% lenient is NOT
reproduced by the product path in this run (differences of this size are within noise).

