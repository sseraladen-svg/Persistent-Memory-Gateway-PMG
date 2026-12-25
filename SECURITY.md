# Security policy

PMG stores personal information and sits between you and your AI tools, so security reports are taken seriously.
PMG is maintained by one person, and the project was concluded on 2026-12-25. Reports are still read, but replies may
be slow and a fix is not guaranteed. Please be patient.

## Reporting a vulnerability

**Do not open a public issue for a security problem.**

1. Preferred: on the repository page open the **Security** tab and choose **Report a vulnerability** (private
   vulnerability reporting). If you do not see that button, use the next option.
2. Otherwise email **sseraladen@gmail.com** with the subject `PMG security`.

Please include what you found, the steps to reproduce it, the version (`pmg --version`) and what an attacker could do.
Describe the problem without a ready-to-use exploit first. Remove any real memories, tokens or API keys from what you send.

You will get an acknowledgement when the report has been read. If a fix is made, you will be told before it is made
public, and you will be credited unless you prefer not to be.

## Supported versions

Only the latest commit on `main` is supported. There are no backported fixes.

## What counts as a security problem

In scope:

- Stored text being treated as an instruction by the model, or a way around the checks that refuse instruction-like
  text and secrets (`pmg/classify.py`, `tests/test_safety.py`).
- A way to read, change or delete memory without the `PMG_TOKEN` when one is set (HTTP MCP server, proxy).
- A way to reach the dashboard from another machine, or to change data from another website (the dashboard checks the
  Host header and requires the `X-PMG-Request` header on every change).
- The token or the upstream API key appearing in logs, in the audit log or in a request forwarded upstream.
- Memory text appearing in the audit log (it must hold only times, event names, ids and lengths).
- Deleting a memory leaving its original messages behind.
- Reading or writing files outside the PMG data folder.

## Known limits (not vulnerabilities)

These are documented gaps, listed in [docs/LIMITATIONS.md](docs/LIMITATIONS.md). Reports about them are welcome as
improvements but are not treated as security bugs:

- One shared token, no user accounts or permissions.
- No HTTPS inside PMG. Use a tunnel or reverse proxy for anything that leaves your computer.
- Stored memory is not encrypted at rest. Use disk encryption.
- A compromised model can store a plausible false fact; the checks catch instructions and secrets, not wrong facts.
- Anything PMG adds to a prompt goes to your model provider.

## Staying safe when you use PMG

- Keep the servers on `127.0.0.1` unless you need otherwise. PMG refuses to listen on any other address without a token.
- Use a long random `PMG_TOKEN` (`python3 -c "import secrets; print(secrets.token_urlsafe(32))"`) and never put it in a URL.
- Review stored memories now and then in the dashboard (`pmg dashboard`, "Show source" shows where each one came from).
- Do not store secrets as memories. PMG refuses the common patterns, but it cannot catch every secret.
