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
(none yet)
