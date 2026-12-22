# E13: do session dates and photo captions in the stored text raise retrieval recall and answer accuracy? (pre-registered 2026-12-22)

Written before any run. Not edited after results; later notes go under "Outcome notes".

## Finding that motivates it
`pmg.bench.from_locomo` keeps only `speaker: text`. It drops every session's `session_N_date_time` and every turn's `blip_caption`
(the description of a shared photo). LoCoMo questions that ask "when did ..." have a date as the gold answer, and some
evidence turns are photos. With the date missing, the memory cannot contain the answer, whatever the retrieval. A real memory
layer stores message timestamps and attachments' descriptions, so the test data should too.

## Change under test
`from_locomo(data, dated=True)` writes each message as `[8 May 2023] Speaker: text` and, when a turn has a photo caption,
appends ` (shared a photo: <caption>)`. CLI flag `--dated` on `bench`, `bench-llm`, `validate`. Default stays off, so earlier
results remain comparable. The answer prompt gets one extra sentence saying bracketed dates are when a message was sent.
Message order, ids and the needed-message mapping do not change.

## Rules
A. Retrieval (`pmg bench locomo10.json`, all questions, keyword search): ADOPT if product-policy recall is at least 0.03 above the
   undated run on the same questions AND product-policy mean tokens are at most 1.35 times the undated run.
B. Answers (E12 workflow, same 100 requested / stride, same model): ADOPT for the answer test if product (budget 400) strict
   accuracy is at least 0.05 above the undated E12 run 1 value (0.333 on 81 questions).
C. The 62% goal is met only if some PMG condition reaches strict accuracy >= 0.62 on a run of at least 100 answered questions.
   Report every condition. The headline condition is fixed in advance as `product (budget 400)`; others are shown but not claimed
   unless rule 1 of E12 (+0.05 over product, <= 800 tokens) holds.
D. At most three variants are tried for this goal (this one plus two follow-ups registered here before they run); all are reported,
   including losses.

## Outcome notes
(none yet)
