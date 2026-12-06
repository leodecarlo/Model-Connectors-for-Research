---
name: antigravity-consultant
description: Use when the user requests Antigravity or when constructive collaboration could materially help solve or review a nontrivial problem.
---

Use the Antigravity Consultant MCP tools. `consult` defaults to Gemini 4 Neon (XHigh). Pass the model the user requests when they choose one. Call `list_models` to look up exact model names if needed. If the chosen model is unavailable, report the issue and ask which available model to use if the user has not authorized a substitute.

Send a self-contained question with only the task context needed to answer it. The brief goes to Google through the signed-in Antigravity CLI. Keep credentials and unrelated private material out of the brief. If an independent solution is valuable, share the problem and constraints before sharing your own approach. For a review, include the specific reasoning or proposed change to challenge.

Work with the consultant to build an explicit, constructive solution. Compare approaches, isolate the unresolved issue, and ask a focused follow-up that proposes a repair or asks for a concrete alternative. Include the relevant earlier advice and the current candidate in follow-ups, since each consultation begins a fresh Antigravity session. Use the resulting exchanges to refine the solution and check consequential claims before presenting it. Codex remains responsible for task decisions and implementation.

Leave the decision to use Antigravity's native Swarm to the consultant. If Antigravity reports that a Swarm run did not complete, identify what the individual consultation established and which checks remain open.
