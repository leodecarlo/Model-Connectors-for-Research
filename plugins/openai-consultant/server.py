"""Expose the signed-in Codex CLI as a local, written consultant for Antigravity."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


VERSION = "0.1.0"
DEFAULT_MODEL = "gpt-6.2-astra"
DEFAULT_EFFORT = "max"
REASONING_LEVELS = ("none", "minimal", "low", "medium", "high", "xhigh", "max")
PROTOCOLS = {"2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"}
MAX_BRIEF_LENGTH = 60_000
CONSULTATION_TIMEOUT = 240
DISABLED_FEATURES = ("shell_tool", "shell_snapshot", "multi_agent", "multi_agent_v2", "apps", "plugins", "hooks")
ADVISOR = Path(__file__).with_name("advisor.md")
TOOLS = [
    {
        "name": "list_models",
        "description": "Read model IDs and reasoning levels available in the local Codex model catalog.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    },
    {
        "name": "consult",
        "description": (
            "Ask one OpenAI model for an explicit, constructive solution, critique, or independent check. "
            "Sends the written brief to OpenAI through the signed-in Codex CLI."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "brief": {"type": "string", "minLength": 1, "maxLength": MAX_BRIEF_LENGTH},
                "model": {"type": "string", "default": DEFAULT_MODEL, "description": "Exact model ID from list_models."},
                "reasoning_effort": {"type": "string", "enum": REASONING_LEVELS, "default": DEFAULT_EFFORT},
            },
            "required": ["brief"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "openWorldHint": True},
    },
]


class ConsultationError(Exception):
    """An actionable error suitable for display by Antigravity."""


def codex_executable():
    executable = shutil.which("codex.exe" if os.name == "nt" else "codex")
    if executable:
        return executable

    if os.name == "nt":
        # A Store installation may be outside the PATH inherited from Antigravity.
        powershell = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        try:
            package = subprocess.run(
                [str(powershell), "-NoProfile", "-NonInteractive", "-Command",
                 "(Get-AppxPackage -Name OpenAI.Codex | Select-Object -First 1).InstallLocation"],
                capture_output=True, encoding="utf-8", errors="replace", timeout=10,
                creationflags=subprocess.CREATE_NO_WINDOW, check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            package = None
        if package and package.returncode == 0 and package.stdout.strip():
            executable = Path(package.stdout.strip()) / "app/resources/codex.exe"
            if executable.is_file():
                return str(executable)

    raise ConsultationError("Install the official Codex CLI and sign in to ChatGPT on this computer.")


def run_codex(executable, args, *, workspace, timeout, prompt=None):
    environment = os.environ.copy()
    for key in ("OPENAI_API_KEY", "CODEX_API_KEY", "OPENAI_BASE_URL"):
        environment.pop(key, None)
    try:
        return subprocess.run(
            [executable, *args], input=prompt or "", capture_output=True, text=True,
            encoding="utf-8", errors="replace", cwd=workspace, env=environment,
            timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ConsultationError("The Codex consultation exceeded its response deadline.") from exc
    except OSError as exc:
        raise ConsultationError("The OpenAI Consultant connector could not start the Codex CLI.") from exc


def failure_message(run):
    # CLI logs may contain details from the brief. Only return generic diagnostics.
    diagnostic = f"{run.stderr}\n{run.stdout}".lower()
    if any(phrase in diagnostic for phrase in ("not logged in", "not authenticated", "unauthorized", "invalid authentication", "401 unauthorized", "codex login")):
        return "Sign in to ChatGPT with the official Codex CLI, then try the consultation again."
    if any(phrase in diagnostic for phrase in ("rate limit", "usage limit", "quota exceeded", "resource_exhausted")):
        return "Codex reported a usage or rate limit."
    if any(phrase in diagnostic for phrase in ("model_not_found", "model not found", "does not support", "not supported when using codex")):
        return "Codex rejected the requested model or reasoning level. Use list_models for available settings."
    return "The Codex CLI did not return written advice. Check Codex sign-in and CLI availability."


def model_catalog(executable, workspace):
    run = run_codex(executable, ["debug", "models"], workspace=workspace, timeout=20)
    if run.returncode:
        raise ConsultationError(failure_message(run))
    try:
        entries = json.loads(run.stdout)["models"]
        return {
            entry["slug"]: (
                entry["display_name"],
                tuple(level["effort"] for level in entry["supported_reasoning_levels"] if level["effort"] in REASONING_LEVELS),
            )
            for entry in entries if entry.get("visibility") == "list"
        }
    except (ValueError, KeyError, TypeError) as exc:
        raise ConsultationError("The local Codex CLI did not return a readable model catalog.") from exc


def list_models():
    executable = codex_executable()
    with tempfile.TemporaryDirectory(prefix="openai-models-") as workspace:
        catalog = model_catalog(executable, workspace)
    return "\n".join(f"{model}\t{name}\t{', '.join(efforts)}" for model, (name, efforts) in catalog.items())


def consult(brief, model=DEFAULT_MODEL, reasoning_effort=DEFAULT_EFFORT):
    if not isinstance(brief, str) or not brief.strip() or len(brief) > MAX_BRIEF_LENGTH:
        raise ConsultationError(f"Provide a nonempty brief of at most {MAX_BRIEF_LENGTH:,} characters.")
    if not isinstance(model, str) or not model.strip():
        raise ConsultationError("Provide an exact Codex model ID from list_models.")
    if reasoning_effort not in REASONING_LEVELS:
        raise ConsultationError("Select a reasoning level shown by list_models.")

    model = model.strip()
    executable = codex_executable()
    with tempfile.TemporaryDirectory(prefix="openai-consultant-") as workspace:
        selected = model_catalog(executable, workspace).get(model)
        if selected is None or reasoning_effort not in selected[1]:
            raise ConsultationError("The requested model and reasoning combination is unavailable. Use list_models.")

        args = [
            "exec", "--ignore-user-config", "--ignore-rules", "--ephemeral", "--skip-git-repo-check",
            "--sandbox", "read-only", "--json", "--color", "never", "--model", model,
            "-c", 'approval_policy="never"', "-c", 'web_search="disabled"',
            "-c", f'model_reasoning_effort="{reasoning_effort}"',
        ]
        for feature in DISABLED_FEATURES:
            args.extend(("--disable", feature))
        args.append("-")
        instructions = ADVISOR.read_text(encoding="utf-8").strip()
        prompt = f"{instructions}\n\nConsultation brief from Antigravity\n\n{brief}"
        run = run_codex(executable, args, workspace=workspace, timeout=CONSULTATION_TIMEOUT, prompt=prompt)

    advice = None
    completed = False
    for line in run.stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "turn.completed":
            completed = True
        if event.get("type") == "item.completed" and event["item"].get("type") == "agent_message":
            advice = event["item"].get("text")
    if run.returncode or not completed or not isinstance(advice, str) or not advice.strip():
        raise ConsultationError(failure_message(run))
    return f"OpenAI model: {model}\nReasoning effort: {reasoning_effort}\n\n{advice.strip()}"


def call_tool(params):
    if not isinstance(params, dict) or not isinstance(params.get("arguments", {}), dict):
        raise ConsultationError("Provide tool arguments as an object.")
    arguments = params.get("arguments", {})
    if params.get("name") == "list_models" and not arguments:
        return list_models()
    if params.get("name") == "consult" and arguments.keys() <= {"brief", "model", "reasoning_effort"}:
        return consult(
            arguments.get("brief"), arguments.get("model", DEFAULT_MODEL), arguments.get("reasoning_effort", DEFAULT_EFFORT),
        )
    raise ConsultationError("Unknown tool or invalid tool arguments.")


def dispatch(message):
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return {"id": None, "error": {"code": -32600, "message": "Invalid request"}}
    if "id" not in message:
        return None

    request_id = message["id"]
    method = message.get("method")
    params = message.get("params", {})
    if method == "initialize":
        version = params.get("protocolVersion") if isinstance(params, dict) else None
        result = {
            "protocolVersion": version if isinstance(version, str) and version in PROTOCOLS else "2025-11-25",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "openai-consultant", "version": VERSION},
            "instructions": "Work with a single OpenAI consultant via the signed-in Codex CLI. Supply a self-contained written brief.",
        }
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        try:
            reply = call_tool(params)
        except ConsultationError as exc:
            result = {"isError": True, "content": [{"type": "text", "text": str(exc)}]}
        else:
            result = {"content": [{"type": "text", "text": reply}]}
    elif method == "ping":
        result = {}
    else:
        return {"id": request_id, "error": {"code": -32601, "message": "Method not found"}}
    return {"id": request_id, "result": result}


def main():
    for line in sys.stdin.buffer:
        try:
            message = json.loads(line)
        except ValueError:
            response = {"id": None, "error": {"code": -32700, "message": "Invalid JSON"}}
        else:
            try:
                response = dispatch(message)
            except Exception as exc:
                print(f"OpenAI Consultant: {type(exc).__name__}", file=sys.stderr)
                response = {"id": message.get("id"), "error": {"code": -32603, "message": "OpenAI Consultant internal error"}}
        if response is not None:
            print(json.dumps({"jsonrpc": "2.0", **response}), flush=True)


if __name__ == "__main__":
    main()
