# Model Connectors for Research

These two plugins let you ask a model from another provider to work on the same research question. You can use them to develop an approach, check a derivation or an argument, or find where a proposed solution fails. The workflow applies across research fields.

| Plugin | Where you use it | Consultant |
| --- | --- | --- |
| [Antigravity Consultant](plugins/antigravity-consultant/) | Codex, including Codex in the ChatGPT desktop app | Google Antigravity through the `agy` CLI. The default is Gemini 4 Neon with XHigh reasoning. |
| [OpenAI Consultant](plugins/openai-consultant/) | Google Antigravity | OpenAI through the `codex` CLI. The default is GPT-6.2 Astra with max reasoning. |

A consultation starts a fresh local CLI session in a temporary directory. Give it a written brief with the problem, constraints, and any material it needs. Review the answer before following up. Each plugin can list the available models on your installation.

## Installation

Clone this repository and use a Python installation available as `python`. Install and sign in to the official CLI used by the connector.

- **Antigravity Consultant.** Open the checkout in Codex and install the plugin from the **Model Connectors for Research** local marketplace. Mention `@Antigravity Consultant` and give it a question to work through.
- **OpenAI Consultant.** From the root of the checkout, run `agy plugin validate --strict ./plugins/openai-consultant` and `agy plugin install ./plugins/openai-consultant`. In Antigravity, use `/openai-consultant` followed by your question.
