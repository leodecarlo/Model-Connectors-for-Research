---
name: openai-consultant
description: Use when the user requests OpenAI Consultant or when constructive collaboration with an independent OpenAI consultant could materially help solve or review a nontrivial problem.
---

Use the OpenAI Consultant MCP tools. `consult` defaults to GPT-6.2 Astra with `max` reasoning. Pass the model or reasoning level the user requests when they choose one. Call `list_models` to look up exact model names and supported reasoning levels if needed. If the chosen setting is unavailable, report the issue and ask the user which setting to use if they have not authorized a substitute.

Send a self-contained question with only the task context needed to answer it. The brief goes to OpenAI through the signed-in Codex CLI. Keep credentials and unrelated private material out of the brief. If an independent solution is valuable, share the problem and constraints before sharing your own approach. For a review, include the specific reasoning or proposed change to challenge.

Work with the consultant to build an explicit, constructive solution. Compare approaches, isolate the unresolved issue, and ask a focused follow-up that proposes a repair or asks for a concrete alternative. Include the relevant earlier advice and the current candidate in follow-ups, since each consultation begins a fresh Codex session. Use the resulting exchanges to refine the solution and check consequential claims before presenting it. Antigravity remains responsible for task decisions and implementation.

Use one OpenAI consultant for this exchange. Keep follow-ups sequential and use the consultant MCP tool without starting Swarm or delegating the consultation to other agents.
