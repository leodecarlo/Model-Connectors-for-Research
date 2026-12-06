"""Local stdio MCP bridge to the official Antigravity CLI."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


ADVISOR = "codex-external-consultant"
DEFAULT_MODEL = "gemini-4-neon-xhigh"
PROTOCOLS = {"2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"}
MAX_BRIEF_LENGTH = 60_000
CONSULTATION_SETTINGS = {
    "agentMode": "",
    "allowNonWorkspaceAccess": False,
    "toolPermission": "strict",
    "permissions": {
        "deny": ["command(*)", "read_file(*)", "write_file(*)", "read_url(*)", "execute_url(*)", "mcp(*)"],
    },
}
ADVICE_SCHEMA = {
    "type": "object",
    "properties": {
        "advice": {"type": "string"},
        "use_swarm": {"type": "boolean"},
    },
    "required": ["advice", "use_swarm"],
    "additionalProperties": False,
}
SWARM_BRIEF = """Work with Codex to develop an explicit, constructive solution to the task below.
Divide distinct lines of reasoning or checks among workers, and reconcile their findings.
Use only the supplied text. Keep workers in the same temporary workspace and require written advice.
Do not run commands, access files or the web, use external MCP tools, or make changes.
Wait for substantive worker findings before reporting. Give explicit steps, important assumptions,
checks, and unresolved questions, and identify which findings came from workers.

Task brief follows.

"""
TOOLS = [
    {
        "name": "list_models",
        "description": "List model names and options reported by the signed-in Antigravity CLI.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {"readOnlyHint": True, "openWorldHint": True},
    },
    {
        "name": "consult",
        "description": (
            "Develop an explicit solution or review with an Antigravity model. "
            "The consultant can choose to enlist Antigravity's native Swarm. "
            "The brief is sent to Google through the official CLI. Include relevant excerpts in text."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "brief": {"type": "string", "minLength": 1, "maxLength": MAX_BRIEF_LENGTH},
                "model": {
                    "type": "string", "minLength": 1, "maxLength": 160,
                    "default": DEFAULT_MODEL,
                    "description": "Exact Antigravity model name or ID. Omit for Gemini 4 Neon (XHigh).",
                },
            },
            "required": ["brief"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "openWorldHint": True},
    },
]


class ConsultationError(Exception):
    """An actionable error suitable for the caller."""


def antigravity_path():
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        installed = Path(local_app_data) / "agy" / "bin" / "agy.exe"
        if installed.is_file():
            return str(installed)
    executable = shutil.which("agy")
    if executable:
        return executable
    raise ConsultationError("Install the official Google Antigravity CLI (agy) on this computer.")


def run_agy(args, *, workspace, timeout, prompt=None):
    try:
        return subprocess.run(
            [antigravity_path(), *args],
            input=prompt or "",
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            cwd=workspace,
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ConsultationError("Antigravity timed out. Try again with a shorter brief or faster model.") from exc
    except OSError as exc:
        raise ConsultationError(f"Windows could not start the Antigravity CLI ({exc.strerror}).") from exc


def agy_failure(run, error=""):
    # Inspect diagnostics locally. Error logs may contain details from the brief.
    diagnostic = f"{error}\n{run.stderr}\n{run.stdout}".lower()
    if any(term in diagnostic for term in (
        "authentication required", "not authenticated", "not logged in", "not signed in",
        "sign in to", "please log in", "please login", "no credentials", "unauthenticated",
    )):
        return "Sign in to Google once in the official Antigravity CLI (agy), then try again."
    if any(term in diagnostic for term in (
        "invalid model selection", "model_not_found", "model not found", "unknown model",
    )):
        return "Antigravity rejected the selected model. Use list_models for available names."
    if any(term in diagnostic for term in ("rate limit", "resource_exhausted", "quota exceeded")):
        return "Antigravity reported a rate or quota limit."
    if any(term in diagnostic for term in ("agent not found", "unknown agent")):
        return "Antigravity could not load the bundled consultant. Check the CLI version and plugin installation."
    if any(term in diagnostic for term in ("print_timeout", "print timeout", "deadline exceeded")):
        return "The Antigravity response deadline expired."
    return f"Antigravity did not return a response (exit {run.returncode}). Check agy in a terminal."


def list_models():
    with tempfile.TemporaryDirectory(prefix="antigravity-models-") as workspace:
        run = run_agy(["models"], workspace=workspace, timeout=25)
    if run.returncode or not run.stdout.strip():
        raise ConsultationError(agy_failure(run))
    return re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", run.stdout).strip()


def run_consultation(brief, model, workspace, *, swarm=False):
    seconds = 180 if swarm else 120
    args = [
        "--input-format", "stream-json", "--output-format", "stream-json",
        "--print-timeout", f"{seconds}s", f"--model={model}",
        "--settings", str(workspace / "consultation-settings.json"),
    ]
    if swarm:
        brief = "/swarm " + SWARM_BRIEF + brief
    else:
        args += ["--agent", ADVISOR, "--disable-slash-commands",
                 "--json-schema", str(workspace / "advice-schema.json")]
    prompt = json.dumps({"event": "user", "message": {"content": brief}}) + "\n"
    run = run_agy(args, workspace=workspace, timeout=seconds + 5, prompt=prompt)

    result = {}
    active_model = None
    read_board = False
    for line in run.stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("event") == "init":
            active_model = event["init"].get("model")
        if event.get("event") == "result":
            result = event["result"]
        if event.get("event") == "step_update":
            step = event["step_update"]
            if step.get("tool_name") == "read_board" and step.get("state") == "DONE":
                tool = step.get("tool_info", {})
                read_board |= bool(tool.get("output") and not tool.get("error"))

    response = result.get("response")
    if run.returncode or result.get("status") != "SUCCESS" or not isinstance(response, str) or not response.strip():
        raise ConsultationError(agy_failure(run, result.get("error", "")))
    if swarm and not read_board:
        raise ConsultationError("Antigravity did not return verifiable evidence of a Swarm board read.")
    return response.strip(), result.get("structured_output"), active_model or model


def consult(brief, model=None):
    if not isinstance(brief, str) or not brief.strip() or len(brief) > MAX_BRIEF_LENGTH:
        raise ConsultationError(f"Provide a nonempty brief of at most {MAX_BRIEF_LENGTH:,} characters.")
    if model is not None and (
        not isinstance(model, str) or not model.strip() or len(model) > 160 or not model.isprintable()
    ):
        raise ConsultationError("Provide a valid Antigravity model name or ID.")

    model = model.strip() if model is not None else DEFAULT_MODEL
    with tempfile.TemporaryDirectory(prefix="antigravity-consultant-") as folder:
        workspace = Path(folder)
        agent_folder = workspace / ".agents" / "agents"
        agent_folder.mkdir(parents=True)
        shutil.copyfile(Path(__file__).with_name("advisor.md"), agent_folder / f"{ADVISOR}.md")
        settings = workspace / "consultation-settings.json"
        settings.write_text(json.dumps(CONSULTATION_SETTINGS), encoding="utf-8")
        (workspace / "advice-schema.json").write_text(json.dumps(ADVICE_SCHEMA), encoding="utf-8")
        response, decision, active_model = run_consultation(brief, model, workspace)
        header = f"Antigravity model: {active_model}"

        if not isinstance(decision, dict) or not isinstance(decision.get("advice"), str):
            return f"{header}\nSwarm decision unavailable.\n\n{response}"
        advice = decision["advice"].strip() or response
        if decision.get("use_swarm") is not True:
            return f"{header}\n\n{advice}"

        try:
            response, _, coordinator_model = run_consultation(brief, model, workspace, swarm=True)
        except ConsultationError as exc:
            return f"{header}\nSwarm did not complete: {exc}\n\nIndividual consultation\n\n{advice}"
        return f"Antigravity Swarm coordinator: {coordinator_model}\n\n{response}"


def tool_response(params):
    if not isinstance(params, dict) or not isinstance(params.get("arguments", {}), dict):
        raise ConsultationError("Provide tool arguments as an object.")
    arguments = params.get("arguments", {})
    if params.get("name") == "list_models" and not arguments:
        return list_models()
    if params.get("name") == "consult" and arguments.keys() <= {"brief", "model"}:
        return consult(arguments.get("brief"), arguments.get("model"))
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
            "serverInfo": {"name": "antigravity-consultant", "version": "0.2.1"},
            "instructions": "Use this server to collaborate on explicit solutions through Google's Antigravity CLI.",
        }
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        try:
            reply = tool_response(params)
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
                print(f"Antigravity Consultant: {type(exc).__name__}", file=sys.stderr)
                response = {
                    "id": message.get("id"),
                    "error": {"code": -32603, "message": "Antigravity Consultant internal error"},
                }
        if response is not None:
            print(json.dumps({"jsonrpc": "2.0", **response}), flush=True)


if __name__ == "__main__":
    main()
