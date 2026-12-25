# Limitations

An honest list of what PMG does not do, what it costs you, and what is unproven. Each item says what it stops you doing.

## Retrieval and accuracy

| Limit | What it stops you doing |
|---|---|
| Finds 56% to 68% of the messages a question needs (keyword search) | Cannot promise the right memory is always loaded. A vague or reworded question may miss. |
| Cannot tell when nothing fits | Questions with no answer still load a few hundred tokens. |
| Keyword search misses paraphrases ("canine" will not find "dog") | Reworded facts need the exact words, or the neighbour/preset settings. |
| Replaces an outdated fact only for numbers and dates | "My dog is now Max" does not replace "My dog is Biscuit"; both stay and can conflict. Use `pmg forget <id>`. |
| Answer accuracy measured on one small model and about 100 questions | Cannot claim a proven 62%, or a ranking against other memory products. Uncertainty is about plus or minus 10 points. |
| The 62% result needs the wider `accuracy` preset (about 1,500 tokens) | The 218-token default is cheaper but less accurate (25% strict / 42% lenient). |
| Lookup time grows with store size (about 14 ms at 100,000 chunks) | Not yet constant-cost for very large stores. |
| Token counts are estimates (about 4 characters per token) | Savings figures are approximate. |
| The waste estimate (echoed words) was never validated | Do not use it to tune rules without checking it first. |

## Connecting to AI tools

| Limit | What it stops you doing |
|---|---|
| Works as a **local** MCP server (stdio) and an OpenAI-compatible **proxy**; both tested with test clients | Not verified inside Claude Desktop, Cursor, ChatGPT or Copilot on a real machine. |
| On the free Claude plan, the Claude Desktop plugin uploaded fine but Claude reported no PMG tools | We could not connect it there. The cause was not confirmed (a plan limit is likely, not proven). |
| MCP only offers tools; the model decides whether to call them | Memory is not guaranteed on every turn through MCP. The proxy path adds memory to every request, so it does not depend on the model. |
| The proxy needs a tool where you can change the API address | Cannot be used with products that fix their own address (the ChatGPT or claude.ai websites). |
| Cloud chat products cannot reach a program on your computer | To use them you need a public HTTPS address (tunnel or host) and a sign-in method they accept. |
| The HTTP server accepts a shared token, not OAuth | Some platforms (for example ChatGPT connectors) may require OAuth, which is not built. |

## Security and business use

| Limit | What it stops you doing |
|---|---|
| One shared token, no user accounts | Cannot separate people's memory or say who did what. Fine for one person or a trusting team. |
| No HTTPS inside PMG | Needs a tunnel or reverse proxy in front for any non-local use. |
| Stored memory is not encrypted | Cannot promise protection if the disk or a backup is stolen. Use disk encryption. |
| The dashboard has no login and refuses non-local addresses | Cannot be shared over a network. |
| Prompt-injection protection catches instructions and secrets, not plausible false facts | A poisoned model could store a harmless-looking wrong fact. Review memories in the dashboard (Show source helps). |
| Everything PMG adds goes to your model provider | Use a local model for sensitive material. |
| The code is public under the MIT licence | The source cannot be kept private for copies already made. |

## Status of the project

The project was concluded on 2026-12-25. The code, tests (137 passing), experiment records and documentation are in
this repository. The open work, if someone continues it, is: a better first stage that does not grow with store
size, paraphrase handling (embeddings with rewriting at save time), text-valued slot keys, per-user accounts with OAuth,
encryption at rest, and running the answer tests with a stronger model.
