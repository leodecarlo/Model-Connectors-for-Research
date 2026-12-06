# OpenAI Consultant

OpenAI Consultant is a local Antigravity plugin for developing and checking explicit solutions with the official OpenAI Codex CLI. The default consultant is **GPT-6.2 Astra** with **max** reasoning. The CLI uses the existing Codex sign-in on this computer.

## Use in Antigravity

In Antigravity, type `/openai-consultant` followed by your question. You can also use its suggested prompt in **Customizations → Installed → OpenAI Consultant**. Start with the problem and constraints for an independent proposal, then use a follow-up to compare approaches and make corrections.

`consult` sends a written brief to OpenAI and returns a single consultant's answer. Each call starts a fresh, ephemeral Codex session. Antigravity carries forward the relevant advice when it asks a follow-up. The consultant runs in a temporary directory with shell, web search, plugins, and agent delegation disabled. `list_models` reads the local Codex model catalog.

The connector's deadline for a consultation is four minutes. Antigravity may prompt for permission to call the MCP tool under its current permission settings.

## Reinstall locally

On a computer with Python, Antigravity CLI, and Codex CLI signed in to ChatGPT, open a terminal in this directory and run:

```powershell
agy plugin validate --strict .
agy plugin install .
```
