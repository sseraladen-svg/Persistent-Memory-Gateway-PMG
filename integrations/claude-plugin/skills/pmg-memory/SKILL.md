---
name: pmg-memory
description: Use the PMG memory tools. At the start of each user message call memory_retrieve; when the user shares a lasting fact or preference call memory_remember.
---

# PMG memory

1. At the start of every user message, call `memory_retrieve` with the user's message and use what it returns.
2. When the user shares a lasting fact, preference or instruction, call `memory_remember` with it.
3. If a memory ends with `(#n short)`, call `memory_expand` with n when you need the full detail.
4. If the user asks to delete something, call `memory_list` and then `memory_forget`.
5. Do not call these tools for one-off questions that need no personal context.
