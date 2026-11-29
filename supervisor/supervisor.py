"""Dispatch supervisor for /super-spec, layer 1. Optional; installed per project (see flows/supervisor.md).

Claude Code runs this file as a hook, so the orchestrator cannot skip it:

  PreToolUse   Agent        an implementer / task-reviewer dispatch must be the one the ledger asks for
                            (role, model); a fork is refused; the previous result must be registered first;
                            the final reviewer is refused while a Task has no PASS
  PreToolUse   SendMessage  a follow-up message to an earlier agent is refused while a change is active
  PreToolUse   Edit, Write, NotebookEdit
                            the orchestrator may not edit product files while a change has open Tasks
  PostToolUse  Agent        the dispatch is written to the ledger with the agent id and the model that really ran
  SubagentStop              the agent's transcript path is stored next to its dispatch (for the layer-2 supervisor)

A subagent's own tool calls (they carry agent_id) are never checked. With no active change every call passes.
A change becomes active at its first implementer dispatch; the change name, the Task number and the role are read
from the dispatch prompt (the skill's templates), the Mode from proposal.md. Nothing is declared by the orchestrator
except the result of each dispatch.

Rules (phases/04-apply.md of the super-spec skill):
  implementer   : the Mode's model; after 2 consecutive FAILs a fresh agent on opus; after 3, ask the user
  task-reviewer : always a fresh agent on sonnet
  an agent is never reused

Command line (run by the orchestrator, or by the layer-2 supervisor for `note`):
  supervisor.py hook                                   read one hook input from stdin
  supervisor.py status                                 active changes and the next dispatch of each open Task
  supervisor.py result <change> <task> <RESULT> [note] RESULT: DONE | BLOCKED | VERIFY_FAIL (implementer),
                                                       PASS | FAIL (task-reviewer), USER_ONE_MORE (the user allowed
                                                       one more round after the cap). <task> is 3, T3, R1T2,
                                                       "Task 3" or "Revision 1 - Task 2". For the final reviewer:
                                                       result <change> FINAL APPROVED | CHANGES_REQUESTED |
                                                       NEEDS_DESIGN_UPDATE
  supervisor.py override <change> <reason>             the user decided the next refusal is wrong: waive it once
  supervisor.py note <change> <text>                   append a layer-2 observation (never blocks anything)
  supervisor.py report <change>                        refusals, deviations, overrides, notes, counts
"""
import json
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent                 # <skill>/supervisor


def find_changes(root: Path) -> Path:
    """The changes folder: <root>/openspec/changes, or <root>/<branch>/openspec/changes (an untracked workspace folder)."""
    plain = root / "openspec" / "changes"
    if plain.is_dir():
        return plain
    try:
        head = (root / ".git" / "HEAD").read_text("utf-8").strip()
        if head.startswith("ref: refs/heads/"):
            branch = root / head[len("ref: refs/heads/"):] / "openspec" / "changes"
            if branch.is_dir():
                return branch
    except OSError:
        pass
    others = sorted(p for p in root.glob("*/openspec/changes") if p.is_dir())
    return others[0] if len(others) == 1 else plain


# The repository root: Claude Code sets CLAUDE_PROJECT_DIR for hooks; the orchestrator runs commands from the root.
ROOT = Path(os.environ.get("SUPERVISOR_ROOT") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).resolve()
CHANGES = Path(os.environ.get("SUPERVISOR_CHANGES") or find_changes(ROOT)).resolve()
# A Task header: `### Task 3: [ ] …`, `### Revision 1 - Task 2: [x] …`, `### [ ] Task 3: …` or `- [ ] **Task 3: …**`.
# Groups: box before the name, revision, number, box after the name.
HEADER = r"(?:#{2,4}|-)[ \t]*(?:\[( |x|X)\][ \t]*)?\**(?:Revision (\d+) - )?Task (\d+)\b\**:?[ \t]*(?:\[( |x|X)\])?"
LEDGER = "supervisor-ledger.json"
ERRORS = Path(os.environ.get("SUPERVISOR_ERRORS") or CHANGES.parent / "supervisor-errors.log")

ESCALATED = "opus"
REVIEWER = "sonnet"
CAP = 3
ROLES = {
    "# Implementer Subagent Prompt": "implementer",
    "# Task Reviewer Subagent Prompt": "task-reviewer",
    "# Final Reviewer Subagent Prompt": "final-reviewer",
}
IMPLEMENTER_RESULTS = ("DONE", "BLOCKED", "VERIFY_FAIL")
REVIEWER_RESULTS = ("PASS", "FAIL")
FINAL = "FINAL"                                        # the ledger's Task key of a final-reviewer dispatch
FINAL_RESULTS = ("APPROVED", "CHANGES_REQUESTED", "NEEDS_DESIGN_UPDATE")
RESULTS = {"implementer": IMPLEMENTER_RESULTS, "task-reviewer": REVIEWER_RESULTS, "final-reviewer": FINAL_RESULTS}
# What the orchestrator may edit while Tasks are open: the folder that holds the artifacts (openspec/, or the
# workspace folder) and local notes. SUPERVISOR_FREE adds top-level folders or file names, separated by commas.
EXTRA = {x.strip().lower() for x in os.environ.get("SUPERVISOR_FREE", "").split(",") if x.strip()}
try:
    ARTIFACTS = {CHANGES.relative_to(ROOT).parts[0].lower()}
except (ValueError, IndexError):
    ARTIFACTS = set()                                  # the changes folder is outside the repository
FREE_DIRS = {".claude", ".git"} | ARTIFACTS | EXTRA
FREE_FILES = {"handoff.md", "backlog.md", "review.md"} | EXTRA
SCRIPT = f'python "{Path(__file__).resolve().as_posix()}"'


def now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------- ledger

def ledger_path(change: str) -> Path:
    return CHANGES / change / LEDGER


def load(change: str) -> list[dict]:
    path = ledger_path(change)
    return json.loads(path.read_text("utf-8")) if path.exists() else []


def save(change: str, entries: list[dict]) -> None:
    path = ledger_path(change)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(entries, ensure_ascii=False, indent=1), "utf-8")
    tmp.replace(path)


class locked:
    """One writer at a time per ledger: the hooks and the layer-2 supervisor run as separate processes."""

    def __init__(self, change: str):
        self.path = CHANGES / change / (LEDGER + ".lock")

    def __enter__(self):
        for _ in range(100):
            try:
                os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                return self
            except FileExistsError:
                try:
                    if time.time() - self.path.stat().st_mtime > 10:      # left behind by a killed process
                        self.path.unlink()
                except OSError:
                    pass
                time.sleep(0.05)
        raise TimeoutError(f"ledger lock busy: {self.path}")

    def __exit__(self, *exc):
        try:
            self.path.unlink()
        except OSError:
            pass


def append(change: str, entry: dict) -> None:
    with locked(change):
        entries = load(change)
        entries.append({"at": now(), **entry})
        save(change, entries)


def active_changes() -> list[str]:
    if not CHANGES.is_dir():
        return []
    return sorted(p.name for p in CHANGES.iterdir()
                  if p.is_dir() and p.name != "archive" and (p / LEDGER).exists())


def task_states(change: str) -> dict[str, bool]:
    """Task key -> done, from the Task headers of tasks.md that carry a `[ ]` / `[x]` box (see HEADER)."""
    path = CHANGES / change / "tasks.md"
    if not path.exists():
        return {}
    found = re.findall(r"^[ \t]*" + HEADER, path.read_text("utf-8"), re.M)
    return {task_key(revision, number): (before or after) != " "
            for before, revision, number, after in found if before or after}


def task_key(revision: str, number: str) -> str:
    """"3" for Task 3, "R1T2" for Revision 1 - Task 2."""
    return f"R{revision}T{number}" if revision else number


def read_task(text: str) -> str:
    """The ledger's Task key from what the orchestrator typed: 3, T3, R1T2, "Task 3", "Revision 1 - Task 2", FINAL."""
    found = re.fullmatch(r"\s*(?:Revision\s*(\d+)\s*-\s*)?Task\s*(\d+)\s*", text, re.I)
    if found:
        return task_key(found.group(1) or "", found.group(2))
    text = text.strip().upper()
    return text[1:] if re.fullmatch(r"T\d+", text) else text


def has_open_tasks(change: str) -> bool:
    return any(not done for done in task_states(change).values())


def mode_model(change: str) -> str | None:
    """The implementer's model from proposal.md `## Mode: TDD (Sonnet)`; None means inherit (Simple)."""
    path = CHANGES / change / "proposal.md"
    text = path.read_text("utf-8") if path.exists() else ""
    found = re.search(r"^## Mode:?\s*(.+)$", text, re.M)
    line = found.group(1).lower() if found else ""
    if "opus" in line:
        return "opus"
    if "sonnet" in line:
        return "sonnet"
    if "simple" in line:
        return None
    return "sonnet"


# ---------------------------------------------------------------- reading a dispatch

def read_dispatch(args: dict) -> dict:
    """Role, change and Task of an Agent call, from the prompt the skill's templates produce."""
    prompt = args.get("prompt", "")
    first = prompt.lstrip().splitlines()[0].strip() if prompt.strip() else ""
    role = ROLES.get(first, "other")
    change = task = None
    found = re.search(r"openspec[\\/]+changes[\\/]+([^\\/`\s]+)[\\/]+(?:design|proposal|tasks)\.md", prompt)
    if found and found.group(1) != "archive":
        change = found.group(1)
    if role in ("implementer", "task-reviewer"):       # the Task header inside TASK_BODY names the Task
        body = prompt.split("**TASK_BODY**", 1)[-1]
        found = re.search(r"^[ \t]*" + HEADER, body, re.M)
        if found:
            task = task_key(found.group(2), found.group(3))
        elif role == "implementer":
            found = re.search(r"\*\*TASK_NUMBER\*\*:\s*`?\s*(?:Task\s*)?(\d+)`?\s*$", prompt, re.M)
            task = found.group(1) if found else None
    if role == "final-reviewer":
        task = FINAL
    return {"role": role, "change": change, "task": task, "model": args.get("model"),
            "fork": args.get("subagent_type") == "fork"}


def dispatches(entries: list[dict], task: str) -> list[dict]:
    return [e for e in entries if e.get("kind") in ("dispatch", "user") and e.get("task") == task]


def required(entries: list[dict], task: str, mode: str | None) -> dict:
    """Who must do the next dispatch of this Task."""
    mine = dispatches(entries, task)
    fails, allowed, last = 0, False, None
    for e in mine:
        if e["kind"] == "user":                       # USER_ONE_MORE
            allowed = True
            continue
        last = e
        result = e.get("result")
        if result in ("FAIL", "VERIFY_FAIL"):
            fails, allowed = fails + 1, False
        elif result == "PASS":
            fails, allowed = 0, False
    if last is not None and not last.get("result"):
        return {"role": "REGISTER", "why": f"the {last['role']} dispatch of Task {task} has no result yet; run: "
                f"{SCRIPT} result <change> {task} <{'|'.join(RESULTS.get(last['role'], REVIEWER_RESULTS))}>"}
    if last is not None and last["role"] == "implementer" and last["result"] == "DONE":
        return {"role": "task-reviewer", "model": REVIEWER}
    if last is not None and last["result"] == "PASS":
        return {"role": "none", "why": f"Task {task} already passed"}
    if fails >= CAP and not allowed:
        return {"role": "ASK-USER", "why": f"Task {task} has {fails} consecutive FAILs: stop and ask the user "
                f"(failure cap). If they allow one more round: {SCRIPT} result <change> {task} USER_ONE_MORE"}
    return {"role": "implementer", "model": ESCALATED if fails >= 2 else mode, "fails": fails}


def model_text(model: str | None) -> str:
    return model if model else "inherit (no model parameter)"


def check_dispatch(d: dict) -> str:
    """Why this Agent call is refused; empty when it may go."""
    role, change, task = d["role"], d["change"], d["task"]
    if d["fork"] and (role != "other" or active_changes()):
        return "a fork inherits the orchestrator's context; dispatch a fresh agent with the role template instead"
    if role == "other":
        return ""
    if not change or not (CHANGES / change).is_dir():
        return (f"this is a {role} dispatch but the change cannot be read from the prompt "
                f"(no openspec/changes/<name>/design.md path of an existing change)")
    if role == "final-reviewer":
        entries = load(change)
        missing = [t for t, done in task_states(change).items()
                   if not done or not any(e.get("result") == "PASS" for e in dispatches(entries, t))]
        if missing and entries:
            return (f"the final reviewer cannot start: Task(s) {', '.join(missing)} are unchecked or have no PASS "
                    f"in the ledger")
        if any(not e.get("result") for e in dispatches(entries, FINAL) if e["kind"] == "dispatch"):
            return (f"the previous final-reviewer dispatch has no result yet; run: {SCRIPT} result {change} {FINAL} "
                    f"<{'|'.join(FINAL_RESULTS)}>")
        return ""
    if not task:
        return f"this is a {role} dispatch but the Task number cannot be read from the prompt"
    need = required(load(change), task, mode_model(change))
    if need["role"] in ("REGISTER", "ASK-USER", "none"):
        return need["why"].replace("<change>", change)
    if need["role"] != role:
        return f"Task {task}: the next dispatch must be a {need['role']} ({model_text(need['model'])}), not a {role}"
    if need["model"] != d["model"]:
        extra = f" after {need['fails']} consecutive FAILs" if need.get("fails", 0) >= 2 else ""
        return (f"Task {task}: this {role} dispatch must use model {model_text(need['model'])}{extra}, "
                f"not {model_text(d['model'])}")
    return ""


# ---------------------------------------------------------------- hook

def take_override(change: str | None) -> str:
    """Use up a waiting override of this change (or of the only active change); returns its reason."""
    names = [change] if change else active_changes()
    for name in names:
        if not name or not ledger_path(name).exists():
            continue
        with locked(name):
            entries = load(name)
            for e in entries:
                if e.get("kind") == "override" and not e.get("used"):
                    e["used"] = now()
                    save(name, entries)
                    return e.get("reason", "")
    return ""


def refuse(change: str | None, rule: str, why: str, tool: str) -> dict | None:
    """Record the refusal and build the hook answer; an override waiting for this change waives it."""
    target = change if change and (CHANGES / change).is_dir() else (active_changes() or [None])[0]
    waived = take_override(target)
    if target:
        append(target, {"kind": "waived" if waived else "refused", "rule": rule, "tool": tool, "reason": why,
                        **({"override": waived} if waived else {})})
    if waived:
        return None
    text = f"super-spec supervisor: {why}"
    if target:
        text += (f" | If the user decides this refusal is wrong: {SCRIPT} override {target} \"<their reason>\"")
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": text}}


def is_product_file(raw: str) -> bool:
    try:
        rel = Path(raw).resolve().relative_to(ROOT)
    except (ValueError, OSError):
        return False                                   # outside the repository
    if not rel.parts:
        return False
    return rel.parts[0].lower() not in FREE_DIRS and rel.name.lower() not in FREE_FILES


def pre_tool(data: dict) -> dict | None:
    tool, args = data.get("tool_name"), data.get("tool_input") or {}
    if tool == "Agent":
        d = read_dispatch(args)
        why = check_dispatch(d)
        if why:
            rule = "fork" if d["fork"] else "dispatch"
            return refuse(d["change"], rule, why, tool)
    elif tool == "SendMessage":
        target = str(args.get("to", ""))
        known = any(e.get("agent_id") == target for c in active_changes() for e in load(c))
        if active_changes() and (args.get("recipient_kind") == "agent" or known):
            return refuse(None, "reuse", f"a follow-up message to agent {target} would reuse it with its old "
                          "context; dispatch a fresh agent instead", tool)
    elif tool in ("Edit", "Write", "NotebookEdit"):
        raw = args.get("file_path") or args.get("notebook_path") or ""
        open_changes = [c for c in active_changes() if has_open_tasks(c)]
        if raw and open_changes and is_product_file(raw):
            return refuse(open_changes[0], "orchestrator-edit", f"the orchestrator may not edit {raw} while "
                          f"{open_changes[0]} has open Tasks; product files change only through an implementer "
                          "dispatch followed by a review", tool)
    return None


def post_agent(data: dict) -> None:
    args, response = data.get("tool_input") or {}, data.get("tool_response") or {}
    d = read_dispatch(args)
    change = d["change"]
    if d["role"] == "other" or not change or not (CHANGES / change).is_dir():
        return
    if not ledger_path(change).exists() and d["role"] != "implementer":
        return                                         # a change becomes active at its first implementer dispatch
    resolved = response.get("resolvedModel") or ""
    deviation = ""
    if d["model"] and resolved and d["model"].lower() not in resolved.lower():
        deviation = f"asked for {d['model']} but {resolved} ran"
    append(change, {"kind": "dispatch", "task": d["task"], "role": d["role"], "model": d["model"],
                    "resolved": resolved, "agent_id": response.get("agentId"), "result": "",
                    "deviation": deviation})


def subagent_stop(data: dict) -> None:
    agent = data.get("agent_id")
    for change in active_changes():
        with locked(change):
            entries = load(change)
            hit = [e for e in entries if e.get("agent_id") == agent]
            if hit:
                hit[-1]["transcript"] = data.get("agent_transcript_path", "")
                hit[-1]["stopped"] = now()
                save(change, entries)
                return


def hook() -> int:
    raw = sys.stdin.buffer.read().decode("utf-8", "replace")
    try:
        data = json.loads(raw)
        event = data.get("hook_event_name")
        if event == "SubagentStop":
            subagent_stop(data)
        elif data.get("agent_id"):
            pass                                       # a subagent's own tool call
        elif event == "PreToolUse":
            answer = pre_tool(data)
            if answer:
                print(json.dumps(answer))
        elif event == "PostToolUse" and data.get("tool_name") == "Agent":
            post_agent(data)
    except Exception as exc:                           # a bug here must not stop the work: let the call pass, keep a trace
        try:
            with ERRORS.open("a", encoding="utf-8") as fh:
                fh.write(f"{now()} {type(exc).__name__}: {exc}\n")
        except OSError:
            pass
    return 0


# ---------------------------------------------------------------- command line

def cmd_result(change: str, task: str, result: str, note: str = "") -> int:
    task = read_task(task)
    entries = load(change)
    if not ledger_path(change).exists():
        print(f"no supervisor ledger for change {change}")
        return 1
    if result == "USER_ONE_MORE":
        append(change, {"kind": "user", "task": task, "result": result, "note": note})
        print("recorded: the user allowed one more round")
        return 0
    waiting = [e for e in entries if e.get("kind") == "dispatch" and e.get("task") == task and not e.get("result")]
    if not waiting:
        print(f"Task {task} has no dispatch waiting for a result")
        return 1
    last = waiting[-1]
    allowed = RESULTS.get(last["role"], REVIEWER_RESULTS)
    if result not in allowed:
        print(f"a {last['role']} dispatch takes one of: {', '.join(allowed)}")
        return 1
    with locked(change):
        entries = load(change)
        last = [e for e in entries if e.get("kind") == "dispatch" and e.get("task") == task and not e.get("result")][-1]
        last["result"], last["result_at"], last["note"] = result, now(), note
        save(change, entries)
    if task == FINAL:
        print(f"recorded final-reviewer {result}")
        return 0
    need = required(entries, task, mode_model(change))
    print(f"recorded Task {task} {last['role']} {result}. Next: " + (
        need.get("why") or f"{need['role']} on {model_text(need.get('model'))}, a fresh agent"))
    return 0


def cmd_status() -> int:
    names = active_changes()
    if not names:
        print("no active change")
    for change in names:
        entries, mode = load(change), mode_model(change)
        print(f"{change} (implementer model: {model_text(mode)})")
        for task, done in task_states(change).items():
            need = required(entries, task, mode)
            what = need.get("why") or f"{need['role']} on {model_text(need.get('model'))}, a fresh agent"
            print(f"  Task {task} [{'x' if done else ' '}] next: {what}")
    return 0


def cmd_report(change: str) -> int:
    folder = CHANGES / change
    if not (folder / LEDGER).exists():
        hits = sorted((CHANGES / "archive").glob(f"*{change}")) if (CHANGES / "archive").is_dir() else []
        folder = hits[-1] if hits else folder
    path = folder / LEDGER
    entries = json.loads(path.read_text("utf-8")) if path.exists() else []
    made = [e for e in entries if e.get("kind") == "dispatch"]
    print(f"{change}: {len(made)} dispatch(es)")
    for kind, title in (("refused", "refused by the supervisor"), ("waived", "refusals waived by the user"),
                        ("note", "layer-2 observations (record only)")):
        rows = [e for e in entries if e.get("kind") == kind and not str(e.get("text", "")).startswith("[ran]")]
        print(f"{title}: {len(rows)}")
        for e in rows:
            text = e.get("reason") or e.get("text") or ""
            print(f"  {e['at']} [{e.get('rule', kind)}] {text}" + (f" | waived: {e['override']}" if e.get("override") else ""))
    ran = [e for e in entries if e.get("kind") == "note" and str(e.get("text", "")).startswith("[ran]")]
    print(f"layer-2 checks that ran: {len(ran)}")
    runs = [e for e in entries if e.get("kind") == "layer2"]
    if runs:
        models = sorted({m for e in runs for m in e.get("models", [])})
        print(f"layer-2 runs with the model recorded: {len(runs)} — models: {', '.join(models) or 'none reported'}; "
              f"cost ${sum(e.get('cost', 0) or 0 for e in runs):.2f}; failed: {sum(1 for e in runs if e.get('error'))}")
    wrong = [e for e in made if e.get("deviation")]
    print(f"model deviations: {len(wrong)}")
    for e in wrong:
        print(f"  {e['at']} Task {e['task']} {e['role']}: {e['deviation']}")
    pending = [e for e in made if not e.get("result")]
    print(f"dispatches without a result: {len(pending)}")
    for task in sorted({e["task"] for e in made if e.get("task")}, key=lambda t: (t.startswith("R"), len(t), t)):
        rows = [e for e in made if e["task"] == task]
        print(f"  Task {task}: " + " → ".join(f"{e['role']}/{e['model'] or 'inherit'}:{e.get('result') or '?'}" for e in rows))
    return 0


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else ""
    if cmd == "hook":
        return hook()
    if cmd == "status":
        return cmd_status()
    if cmd == "result" and len(argv) >= 4:
        return cmd_result(argv[1], argv[2], argv[3].upper(), " ".join(argv[4:]))
    if cmd == "override" and len(argv) >= 3:
        if not ledger_path(argv[1]).exists():
            print(f"no supervisor ledger for change {argv[1]}")
            return 1
        append(argv[1], {"kind": "override", "reason": " ".join(argv[2:])})
        print("recorded: the next refusal for this change is waived once")
        return 0
    if cmd == "note" and len(argv) >= 3:
        if not (CHANGES / argv[1]).is_dir():           # the first dispatch is checked before the ledger exists
            print(f"no change folder {argv[1]}")
            return 1
        append(argv[1], {"kind": "note", "text": " ".join(argv[2:])})
        print("noted")
        return 0
    if cmd == "report" and len(argv) >= 2:
        return cmd_report(argv[1])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
