<div align="center">

# Persistent Memory Gateway

### Long-term memory for any AI model, that sends a few hundred tokens instead of the whole history.

PMG remembers what matters about you, keeps every original message underneath, and hands a model only the few lines
a question needs. It is a memory layer, not another chatbot.

[![CI](https://github.com/sseraladen-svg/Persistent-Memory-Gateway-PMG/actions/workflows/ci.yml/badge.svg)](https://github.com/sseraladen-svg/Persistent-Memory-Gateway-PMG/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB.svg?logo=python&logoColor=white)](https://www.python.org)
[![MCP](https://img.shields.io/badge/Protocol-MCP-6E56CF.svg)](https://modelcontextprotocol.io)
[![Dependencies](https://img.shields.io/badge/runtime%20dependencies-0-2EA44F.svg)](pyproject.toml)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

[What it does](#what-it-does) · [Quick start](#quick-start) · [Connect it](#connect-it-to-an-ai-tool) · [How it works](#how-it-works) · [Results](#measured-results) · [Limits](#limits) · [Key to the next version](#key-to-the-next-version) · [Contributing](#contributing)

<img src="docs/assets/dashboard-overview.png" alt="The PMG dashboard overview: memories stored, tokens loaded per request, percent saved, lookup time, memories by kind, recent activity and backup buttons." width="80%">

</div>

---

> **Status: concluded (2026-12-25), open for contributions.** The code, 137 tests and every experiment record are here,
> including the ideas that failed. Read [docs/FINDINGS.md](docs/FINDINGS.md) and [docs/LIMITATIONS.md](docs/LIMITATIONS.md)
> before relying on any number below.

## What it does

Every AI chat starts from zero. The usual fix is to paste more history into the prompt, which costs tokens, slows
answers and buries the useful part. PMG sits beside the tools you already use and does this instead:

| | |
|---|---|
| **Remember** | Keeps every message word for word, and turns lasting facts, preferences and instructions into small chunks. |
| **Select** | For each message, loads only the chunks that match it, inside a hard token budget. |
| **Stay current** | A changed number or date replaces the old note instead of stacking next to it. |
| **Protect** | Refuses secrets and text that tries to give the model instructions. Optional access token and audit log. |
| **Show** | A dashboard shows what is stored, what each question costs, where each memory came from, and lets you back it up. |
| **Work anywhere** | One local memory for any tool that speaks MCP or lets you set an OpenAI-compatible address. |

**Measured, not promised:** on real data the default sends **218 tokens (1.1% of the history)** on LoCoMo and
**375 tokens (0.3%)** on LongMemEval, in 8 to 14 ms, with no services to run and no runtime dependencies. An opt-in
accuracy preset sends about 1,400 tokens and answered 56% of questions on a lenient match (35% strict) with a small open model.

### The full picture, in one view

| | Today (built and tested) | Potential (what the design allows, not yet built or proven) |
|---|---|---|
| Storing | Raw log, chunks, gists; rule-based or model-assisted classification; real deletion | Rewrite each chunk to stand alone when saved, so short replies become findable |
| Finding | Keyword search with a relative cutoff, neighbour turns, an accuracy preset | Hybrid keyword and meaning search, and an index whose cost does not grow with store size |
| Staying current | Replaces outdated numbers and dates | Replaces changed words too (a renamed pet), with model-assigned slot keys |
| Connecting | Local MCP server, OpenAI-compatible proxy, HTTP with a token | Sign-in (OAuth) for cloud platforms, so ChatGPT and claude.ai can connect |
| Teams | One shared token, audit log | Per-user memory spaces and permissions, encryption at rest |
| Proof | Pre-registered experiments on two real datasets | A stronger answering model, more datasets, real user conversations |

## Quick start

You need Python 3.10 or newer.

```bash
git clone https://github.com/sseraladen-svg/Persistent-Memory-Gateway-PMG
cd Persistent-Memory-Gateway-PMG
pip install -e ".[mcp]"        # drop [mcp] if you only need the proxy, dashboard and command line

pmg --version
pmg add Remember that my dog is named Biscuit
pmg search what should my dog eat
pmg dashboard                  # opens the dashboard in your browser
```

Your memory lives in one file in `~/.pmg` (on Windows `C:\Users\<you>\.pmg`). `pmg forget <id>` deletes a memory and its
original messages. On Windows PowerShell use `where.exe pmg` to find the program.

## Connect it to an AI tool

| Route | Use it when | Status |
|---|---|---|
| **Proxy** | Your tool lets you set an OpenAI-compatible base URL (frameworks, routers, editor extensions) | Tested with a test upstream. Adds memory to every request, so it does not depend on the model. |
| **MCP, local** | Claude Code, Cursor, VS Code and other apps that start a local MCP server | Tested with test clients. Not confirmed inside Claude Desktop on a free plan. The model decides when to call the tools. |
| **MCP, over HTTP** | Cloud platforms that accept a connector URL | Needs a tunnel or host for HTTPS and `PMG_TOKEN`. Platforms that require OAuth are not supported yet. |

```bash
pmg proxy --upstream https://openrouter.ai/api/v1 --port 8766   # then set your tool's base URL to http://127.0.0.1:8766/v1
claude mcp add pmg -- pmg mcp                                    # Claude Code
PMG_TOKEN=<long random value> pmg mcp --http --port 8765         # remote clients, token required
```

Step-by-step setup, Windows notes and a Claude plugin are in [docs/INTEGRATION.md](docs/INTEGRATION.md) and
[`integrations/`](integrations). Try it: say "Remember that my audit deadline is March 3", open a new chat, and ask
"When is my audit deadline?".

## How it works

```mermaid
flowchart TB
    U[You] --> C[Any AI tool]
    C -- "MCP tools" --> M["MCP server<br/>(token check, audit log)"]
    C -- "OpenAI-compatible calls" --> P["Proxy<br/>(token check, audit log)"]
    M --> K
    P --> K
    P -- "request with memory added" --> UP[Your model API]
    K["PMG core<br/>store: classify, refuse secrets and instructions, replace outdated values<br/>ask: standing instructions + best matches inside a token budget"]
    K <--> S[("One SQLite file<br/>raw log - chunks - gists")]
    D[Dashboard and CLI] --> K
    R[rules.json] --> K
    L["Optional model<br/>(classify and tune only)"] -.-> K
```

Nothing is lost: compact text is what gets loaded, and the original messages stay underneath (`memory_expand` returns
them). The token budget and chunk limit cap every request, so what is added does not grow with what you have stored.
The longer walkthrough, with the file behind each step, is in [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md).

## Measured results

Our own runs on real datasets, keyword search. Not published scores and not comparable with other systems' numbers.
Every experiment's rule was written before it was run. Details, failures included: [docs/FINDINGS.md](docs/FINDINGS.md).

| | LoCoMo (1,981 questions) | LongMemEval (500 questions) |
|---|---|---|
| Full history per question | 20,555 tokens | 124,178 tokens |
| PMG default loads | 218 tokens (1.1%) | 375 tokens (0.3%) |
| Needed messages found | 56% | 68% |
| Lookup time | about 8 ms | about 14 ms |

Answers from a real model (qwen2.5:7b, 103 LoCoMo questions, same questions for every row):

| Memory | Tokens | Strict | Lenient | Self-judged |
|---|---|---|---|---|
| PMG default | 340 | 25% | 44% | 29% |
| PMG accuracy preset | 1,461 | 35% | 56% | 43% |
| Plain embedding search, 10 results | 484 | 18% | 37% | 29% |
| Plain embedding search, 30 results | 1,272 | 31% | 49% | 37% |
| No memory | 75 | 1% | 0% | 0% |

Read these with care: one small model, about 100 questions, an uncertainty of about plus or minus 10 points. Earlier runs of the
benchmark version of the wide setting reached 63% to 64% lenient, the only readings above 62%; the product preset reached 56%. Quote a score only with its name
(strict, lenient or self-judged) and its token count.

## Limits

The ones that matter most (the full list is in [docs/LIMITATIONS.md](docs/LIMITATIONS.md)):

- **Finding the right messages is the weak point.** The default finds 56% to 68% of the messages a question needs.
- **Cannot tell when nothing fits.** Unanswerable questions still load a few hundred tokens.
- **Misses reworded facts.** "Canine" will not find "dog". A renamed pet leaves two notes (use `pmg forget`).
- **Not proven in real apps.** The MCP server was not confirmed inside Claude Desktop, Cursor or ChatGPT.
- **Not built for teams yet.** One shared token, no HTTPS or encryption inside PMG, no per-user accounts.

## Key to the next version

Reading the saved answers showed where the gain is. When the needed message was loaded, the model was right about
75% to 85% of the time, but the needed message was loaded in only about half the questions. **Retrieval, not storage or
the model, is the lever.** In order:

1. **Make each memory findable when it is saved.** A cheap model rewrites it to stand alone (who, what, when) and adds
   a few synonyms. Test: recall on LoCoMo above 0.60 at the 218-token default.
2. **Hybrid search with a real embedding model, plus a first stage that does not grow with store size.** Our single small
   model lost to keywords, so this needs a stronger model and the same test.
3. **Replace changed words, not only numbers.** Model-assigned slot keys. Test: replacement rate on messy real phrasing.
4. **Connect for real.** Confirm the MCP server inside Claude Desktop, Cursor and VS Code, and add OAuth for cloud platforms.
5. **Make it multi-user.** Per-user memory spaces, permissions and encryption at rest.
6. **Re-run the answer tests with a stronger model and more data,** with the pass rules written first.

Every item follows the repository's rule: write the test and pass/fail number first, compare against a strong
baseline, record failures. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Dashboard

```bash
pmg dashboard
```

- **Overview.** Memories stored, original messages kept, tokens loaded per request, percent saved, median lookup time, a
  breakdown by kind, recent activity from the audit log, and one-click backup and restore.
- **Playground.** Type a message and watch a strip fill with the memories PMG would add, measured against your token
  budget. Nothing is sent anywhere.
- **Memory.** Search, add and delete what is stored. Deleting asks first. "Show source" opens the original messages
  behind a memory.
- **Rules.** Edit the budget and limits, review each kind, or edit the whole rules file as JSON with validation.

The usage line shows loaded tokens against everything stored, the number of raw messages kept, median lookup time and
(through the proxy) an estimate of how much loaded memory the reply actually used. The dashboard accepts only local
connections and requires a custom header on every change.

## Command line

| Command | Purpose |
|---|---|
| `pmg add <text>` | Remember something. Add `--kind fact` to store it exactly as written. |
| `pmg search <message>` | Show what would be loaded for a message. |
| `pmg list` | List stored memories. |
| `pmg forget <id>` | Delete one memory and its raw messages. |
| `pmg stats` | Show size and token savings. |
| `pmg rules` | Validate the rules file and show where it lives. |
| `pmg bench <file>` | Measure tokens loaded against recall on LoCoMo, LongMemEval or your own JSON. |
| `pmg bench-llm <file>` | Ask a real model the questions under each memory policy (uses API calls). |
| `pmg validate <file>` | Run the real-data checks and write one report, `pmg-validation.md`. |
| `pmg dashboard` / `pmg proxy` / `pmg mcp` | Run the dashboard, proxy or MCP server. |

Benchmark steps are in [docs/BENCHMARKS.md](docs/BENCHMARKS.md). Large dataset files are read one item at a time.

## Configuration

Behavior lives in [`rules.json`](pmg/rules.default.json), copied to `~/.pmg/rules.json` on first use. Set `PMG_DATA`
to keep your data somewhere else.

| Setting | Meaning |
|---|---|
| `budget_tokens` | Most memory loaded for one request (default 400). |
| `always_load_share` | Part of the budget kept for standing instructions (default 0.4). |
| `max_chunks` | Most memories loaded for one request (default 6). |
| `kinds.*` | Trigger phrases, ranking weight, always-load flag and recency half-life per kind. |
| `never_store_patterns` | Regular expressions for content that must never be saved. |

Settings on the `Memory` object, for developers:

| Setting | Default | Meaning |
|---|---|---|
| `supersede` | on | Replace a note when a new one changes only its trailing value. |
| `neighbours` / `neighbour_radius` | 0 (off) / 1 | Also load the raw messages around the top N matches. Helped on LoCoMo, not on LongMemEval. The accuracy preset uses 8 and 2. |
| `common_df` | 0 (off) | Drop very common query words. Faster at 100,000 chunks, not adopted by default. |
| `evidence_rule` | off | Load nothing unless the matches share informative words. Did not pass its test. |

**Accuracy preset (opt-in).** Set `PMG_PRESET=accuracy` before starting `pmg mcp` or `pmg proxy` to load the 8 best matches plus 2 raw messages on
each side, up to 1,700 tokens, instead of 400. On LoCoMo it found 82% of the needed messages (58% for the default) and, with a small open model, scored
63% on a lenient match / 37% strict, against 42% / 25% for the default (see `experiments/e14_wide_windows`). It costs about four times the tokens.
In PowerShell: `$env:PMG_PRESET="accuracy"`. It needs raw messages in the log, which every normal save and the proxy already write.

To classify with a model, set `PMG_LLM_BASE_URL` and `PMG_LLM_MODEL` (and `PMG_LLM_KEY` if needed) to any
OpenAI-compatible endpoint, such as a local Ollama model.

## Project layout

```
pmg/
  core:      store.py  classify.py  rules.py  config.py  textutil.py  ledger.py  waste.py  llm.py  auth.py
  adapters:  mcp_server.py  proxy.py  dashboard.py  cli.py
  measuring: bench.py  bench_llm.py  embed.py  ann.py
  assets:    rules.default.json  web/index.html
tests/         137 tests: core, safety, concurrency, speed path, auth, proxy, MCP, dashboard, benchmarks
experiments/   one folder per experiment: protocol written first, then results
integrations/  an experimental Claude plugin
docs/          FINDINGS.md, LIMITATIONS.md, HOW_IT_WORKS.md, INTEGRATION.md, BENCHMARKS.md
legacy/        the original chat client this project grew from
```

```bash
python -m unittest discover -s tests -v     # run the tests
```

## Contributing

**Contributions are welcome**: issues, pull requests, tests, docs and re-runs of the experiments. Read
[CONTRIBUTING.md](CONTRIBUTING.md) first: new ideas are accepted only after a test written in advance, and failed
results are recorded, not hidden. Report security problems privately as described in [SECURITY.md](SECURITY.md).
See the [changelog](CHANGELOG.md) for what has changed.

## License

[MIT](LICENSE). You may use, copy, change and sell it, including in closed products, as long as the licence notice stays.

<div align="center">

Built by [@sseraladen-svg](https://github.com/sseraladen-svg)

</div>
