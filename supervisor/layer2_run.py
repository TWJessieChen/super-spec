"""Dispatch supervisor for /super-spec, layer 2 launcher. Optional; installed per project (see flows/supervisor.md).

Claude Code runs this file as a PreToolUse command hook on Agent, Bash and PowerShell. When the call is a role
dispatch (implementer / task-reviewer / final-reviewer) or a `supervisor.py result …` command, it starts the layer-2
supervisor as a separate headless Claude run (`claude -p --model <MODEL> --output-format json`) that follows
layer2.md, and writes to the ledger which model really answered (the `modelUsage` keys of the run's JSON result),
what it cost and whether it failed. `supervisor.py report <change>` prints those numbers.

It never blocks: it prints nothing and always exits 0, whatever happens. Errors go to errors.log.

Why not a `type: agent` hook: such a hook leaves no transcript and no record of the model that ran, so "layer 2
runs on Opus" could not be confirmed.
"""
import json
import os
import re
import shutil
import subprocess
import sys

import supervisor

MODEL = os.environ.get("SUPERVISOR_LAYER2_MODEL") or "claude-opus-5-5"
TIMEOUT = 165                                          # the hook itself is given 180 s
GUIDE = supervisor.HERE / "layer2.md"
TEMPLATES = supervisor.HERE.parent / "prompts"
NOTE = f"python {(supervisor.HERE / 'supervisor.py').as_posix()} note"      # layer2.md tells the run to type exactly this
NOTE_RULE = f"Bash({NOTE} *)"
RESULT_COMMAND = re.compile(r"supervisor\.py[\"']?\s+result\s+(\S+)\s+(.+)")


def claude_command() -> list[str]:
    """SUPERVISOR_CLAUDE (parts separated by `|`) replaces the real program in the tests."""
    fake = os.environ.get("SUPERVISOR_CLAUDE")
    if fake:
        return fake.split("|")
    found = shutil.which("claude")
    if not found:
        raise FileNotFoundError("claude is not on PATH")
    return [found]


def subject(data: dict) -> tuple[str, str] | None:
    """(change, what is checked) when this tool call is something layer 2 supervises, else None."""
    if data.get("hook_event_name") != "PreToolUse" or data.get("agent_id"):
        return None                                    # a subagent's own tool call is never supervised
    tool, args = data.get("tool_name"), data.get("tool_input") or {}
    if tool == "Agent":
        d = supervisor.read_dispatch(args)
        if d["role"] == "other" or not d["change"]:
            return None
        change, what = d["change"], f"dispatch {d['role']} Task {d['task']}"
    elif tool in ("Bash", "PowerShell"):
        found = RESULT_COMMAND.search(str(args.get("command", "")))
        if not found:
            return None
        change, what = found.group(1).strip("\"'"), f"result {found.group(2).strip()[:60]}"
    else:
        return None
    return (change, what) if (supervisor.CHANGES / change).is_dir() else None


def run(data: dict, change: str, what: str) -> None:
    prompt = (f"Read the file {GUIDE} and follow it exactly. You never block: the check always passes.\n"
              f"NOTE_COMMAND: {NOTE}\n"
              f"CHANGES_DIR: {supervisor.CHANGES}\n"
              f"TEMPLATES_DIR: {TEMPLATES}\n"
              f"The hook input JSON is: {json.dumps(data, ensure_ascii=False)}")
    entry = {"kind": "layer2", "what": what, "asked": MODEL, "models": [], "cost": 0, "error": ""}
    try:
        done = subprocess.run(
            [*claude_command(), "-p", "--model", MODEL, "--output-format", "json",
             "--allowedTools", "Read", "Grep", "Glob", NOTE_RULE],
            input=prompt.encode("utf-8"), capture_output=True, timeout=TIMEOUT, cwd=str(supervisor.ROOT),
            env={**os.environ, "SUPERVISOR_LAYER2": "1", "SUPERVISOR_ROOT": str(supervisor.ROOT),
                 "SUPERVISOR_CHANGES": str(supervisor.CHANGES)})
        answer = json.loads(done.stdout.decode("utf-8", "replace"))
        entry["models"] = sorted(answer.get("modelUsage") or {})
        entry["cost"] = answer.get("total_cost_usd") or 0
        entry["seconds"] = round((answer.get("duration_ms") or 0) / 1000)
        if answer.get("is_error"):
            entry["error"] = str(answer.get("result") or answer.get("subtype") or "error")[:200]
        elif MODEL not in entry["models"]:
            entry["error"] = f"asked for {MODEL} but it is not among the models that ran"
    except Exception as exc:
        entry["error"] = f"{type(exc).__name__}: {exc}"[:200]
    supervisor.append(change, entry)


def main() -> int:
    if os.environ.get("SUPERVISOR_LAYER2"):
        return 0                                       # a tool call of the layer-2 run itself
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        found = subject(data)
        if found:
            run(data, *found)
    except Exception as exc:
        try:
            with supervisor.ERRORS.open("a", encoding="utf-8") as fh:
                fh.write(f"{supervisor.now()} layer2 {type(exc).__name__}: {exc}\n")
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
