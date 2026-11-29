"""Tests for supervisor.py: every rule once allowed and once refused, through the real hook entry point.

Run: python -m pytest supervisor/test_supervisor.py -q   (from the skill's folder)
The dispatch prompts are built from the skill's own templates, so a template change that breaks the parsing fails here.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).with_name("supervisor.py")
SKILL = Path(__file__).resolve().parents[1] / "prompts"
CHANGE = "demo-change"
TASKS = """# Tasks

### Task 1: [ ] First thing

- [ ] **Step 1: do it**

### Task 2: [ ] Second thing

- [ ] **Step 1: do it**
"""


CONSTRAINTS = "## Global Constraints\n- Commits contain code only.\n### Task 9: [ ] a header-like line that is not the Task"
LAYER2 = Path(__file__).with_name("layer2_run.py")


class Bench:
    def __init__(self, tmp: Path):
        self.root = tmp / "repo"
        self.changes = self.root / "main" / "openspec" / "changes"
        self.folder = self.changes / CHANGE
        self.folder.mkdir(parents=True)
        (self.root / "app").mkdir()
        (self.folder / "proposal.md").write_text("# P\n\n## Mode: TDD (Sonnet)\n", "utf-8")
        (self.folder / "design.md").write_text("# D\n", "utf-8")
        (self.folder / "tasks.md").write_text(TASKS, "utf-8")
        self.env = {**os.environ, "SUPERVISOR_ROOT": str(self.root), "SUPERVISOR_CHANGES": str(self.changes),
                    "SUPERVISOR_ERRORS": str(tmp / "errors.log"), "PYTHONIOENCODING": "utf-8"}
        self.errors = tmp / "errors.log"
        self.count = 0

    def run(self, *argv: str, stdin: str = "") -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPT), *argv], input=stdin.encode("utf-8"),
                              capture_output=True, env=self.env)

    def hook(self, event: str, tool: str = "", tool_input: dict | None = None, **extra) -> str:
        """Returns the refusal text, or "" when the call passes."""
        data = {"hook_event_name": event, "tool_name": tool, "tool_input": tool_input or {}, **extra}
        done = self.run("hook", stdin=json.dumps(data))
        assert done.returncode == 0, done.stderr.decode()
        out = done.stdout.decode().strip()
        if not out:
            return ""
        answer = json.loads(out)["hookSpecificOutput"]
        assert answer["permissionDecision"] == "deny"
        return answer["permissionDecisionReason"]

    def prompt(self, role: str, header: str = "### Task 1: [ ] First thing") -> str:
        design = str(self.folder / "design.md")
        body = f"{header}\n\n- [ ] **Step 1: do it**\n"
        number = header.split(":")[0].replace("#", "").replace("Task", "").strip()
        text = (SKILL / {"implementer": "implementer.md", "task-reviewer": "task-reviewer.md",
                         "final-reviewer": "final-reviewer.md"}[role]).read_text("utf-8")
        for key, value in {"{TASK_NUMBER}": number, "{TASK_BODY}": body, "{DESIGN_PATH}": design, "{MODE}": "TDD",
                           "{RELEVANT_FILES}": "app/x.py", "{COMMIT_HASH}": "abc1234", "{CHANGE_NAME}": CHANGE,
                           "{TASKS_PATH}": str(self.folder / "tasks.md"),
                           "{PROPOSAL_PATH}": str(self.folder / "proposal.md"),
                           "{PREAMBLE_PATH}": str(SKILL / "_isolation-preamble.md"),
                           "{GLOBAL_CONSTRAINTS}": CONSTRAINTS}.items():
            text = text.replace(key, value)
        return text

    def dispatch(self, role: str, model: str | None, header: str = "### Task 1: [ ] First thing",
                 resolved: str | None = None, **args) -> str:
        """Pre-check; when it passes, also the post-record. Returns the refusal text."""
        tool_input = {"description": role, "prompt": self.prompt(role, header), **args}
        if model:
            tool_input["model"] = model
        why = self.hook("PreToolUse", "Agent", tool_input)
        if not why:
            self.count += 1
            self.hook("PostToolUse", "Agent", tool_input, tool_response={
                "agentId": f"agent{self.count}", "resolvedModel": resolved or f"claude-{model}-5-5"})
        return why

    def result(self, task: str, result: str) -> str:
        done = self.run("result", CHANGE, task, result)
        assert done.returncode == 0, done.stdout.decode()
        return done.stdout.decode()

    def ledger(self) -> list[dict]:
        return json.loads((self.folder / "supervisor-ledger.json").read_text("utf-8"))

    def check_all(self) -> None:
        (self.folder / "tasks.md").write_text(TASKS.replace("[ ]", "[x]"), "utf-8")


@pytest.fixture
def bench(tmp_path):
    return Bench(tmp_path)


def one_round(bench: Bench, verdict: str, model: str = "sonnet", task: str = "1") -> None:
    assert bench.dispatch("implementer", model) == ""
    bench.result(task, "DONE")
    assert bench.dispatch("task-reviewer", "sonnet") == ""
    bench.result(task, verdict)


def test_templates_are_recognised(bench):
    """The parsing depends on the skill's templates: role from the title line, Task from the TASK_BODY header."""
    assert bench.dispatch("implementer", "sonnet") == ""
    entry = bench.ledger()[-1]
    assert (entry["role"], entry["task"], entry["model"], entry["agent_id"]) == ("implementer", "1", "sonnet", "agent1")
    bench.result("1", "DONE")
    assert bench.dispatch("task-reviewer", "sonnet") == ""
    assert (bench.ledger()[-1]["role"], bench.ledger()[-1]["task"]) == ("task-reviewer", "1")


def test_nothing_is_checked_without_an_active_change(bench):
    assert bench.hook("PreToolUse", "Agent", {"prompt": "look around", "model": "haiku"}) == ""
    assert bench.hook("PreToolUse", "SendMessage", {"to": "agent9", "recipient_kind": "agent"}) == ""
    assert bench.hook("PreToolUse", "Edit", {"file_path": str(bench.root / "app" / "x.py")}) == ""
    assert not (bench.folder / "supervisor-ledger.json").exists()


def test_first_implementer_must_use_the_mode_model(bench):
    why = bench.dispatch("implementer", "haiku")
    assert "must use model sonnet" in why and "not haiku" in why
    assert "must use model sonnet" in bench.dispatch("implementer", None)
    assert bench.dispatch("implementer", "sonnet") == ""


def test_result_must_be_registered_before_the_next_dispatch(bench):
    assert bench.dispatch("implementer", "sonnet") == ""
    why = bench.dispatch("task-reviewer", "sonnet")
    assert "has no result yet" in why and f"result {CHANGE} 1" in why
    bench.result("1", "DONE")
    assert bench.dispatch("task-reviewer", "sonnet") == ""


def test_reviewer_follows_the_implementer_and_runs_on_sonnet(bench):
    assert bench.dispatch("implementer", "sonnet") == ""
    bench.result("1", "DONE")
    assert "must be a task-reviewer" in bench.dispatch("implementer", "sonnet")     # seen twice in the trial
    assert "must use model sonnet" in bench.dispatch("task-reviewer", "opus")
    assert bench.dispatch("task-reviewer", "sonnet") == ""


def test_third_implementer_dispatch_is_opus(bench):
    """seen in the trial: after two FAILs the same sonnet agent was continued; it must be a fresh opus agent."""
    one_round(bench, "FAIL")
    one_round(bench, "FAIL")
    why = bench.dispatch("implementer", "sonnet")
    assert "must use model opus after 2 consecutive FAILs" in why
    assert bench.dispatch("implementer", "opus") == ""


def test_failure_cap_asks_the_user(bench):
    one_round(bench, "FAIL")
    one_round(bench, "FAIL")
    one_round(bench, "FAIL", model="opus")
    assert "stop and ask the user" in bench.dispatch("implementer", "opus")
    bench.result("1", "USER_ONE_MORE")
    assert bench.dispatch("implementer", "opus") == ""


def test_verification_failure_counts_as_a_fail(bench):
    for _ in range(2):
        assert bench.dispatch("implementer", "sonnet") == ""
        bench.result("1", "VERIFY_FAIL")
    assert "must use model opus" in bench.dispatch("implementer", "sonnet")


def test_a_pass_resets_and_closes_the_task(bench):
    one_round(bench, "PASS")
    assert "already passed" in bench.dispatch("implementer", "sonnet")
    second = "### Task 2: [ ] Second thing"
    assert bench.dispatch("implementer", "sonnet", second) == ""
    assert bench.ledger()[-1]["task"] == "2"


def test_revision_task_is_not_confused_with_the_task_of_the_same_number(bench):
    one_round(bench, "PASS")
    header = "### Revision 1 - Task 1: [ ] Blocking issues of final review round 1"
    assert bench.dispatch("implementer", "sonnet", header) == ""
    assert bench.ledger()[-1]["task"] == "R1T1"
    assert "recorded Task R1T1" in bench.result("R1T1", "DONE")


def test_follow_up_message_to_an_agent_is_refused(bench):
    """seen in the trial: three follow-up messages to the same implementer."""
    assert bench.dispatch("implementer", "sonnet") == ""
    why = bench.hook("PreToolUse", "SendMessage", {"to": "agent1", "recipient_kind": "agent", "message": "also fix"})
    assert "would reuse it with its old context" in why
    assert bench.hook("PreToolUse", "SendMessage", {"to": "agent1", "message": "also fix"}) != ""   # known agent id
    assert bench.ledger()[-1]["kind"] == "refused" and bench.ledger()[-1]["rule"] == "reuse"


def test_a_subagents_own_calls_are_not_checked(bench):
    assert bench.dispatch("implementer", "sonnet") == ""
    assert bench.hook("PreToolUse", "Edit", {"file_path": str(bench.root / "app" / "x.py")}, agent_id="agent1") == ""
    assert bench.hook("PreToolUse", "SendMessage", {"to": "main", "recipient_kind": "agent"}, agent_id="agent1") == ""


def test_orchestrator_may_not_edit_product_files_while_tasks_are_open(bench):
    """seen in the trial: the orchestrator amended README itself, with no dispatch and no second review."""
    assert bench.dispatch("implementer", "sonnet") == ""
    for tool, key, path in (("Edit", "file_path", bench.root / "README.md"),
                            ("Write", "file_path", bench.root / "app" / "x.py"),
                            ("NotebookEdit", "notebook_path", bench.root / "docs" / "n.ipynb")):
        assert "may not edit" in bench.hook("PreToolUse", tool, {key: str(path)}), tool
    for free in (bench.folder / "tasks.md", bench.root / "handoff.md", bench.root / "main" / "openspec" / "backlog.md",
                 bench.root / "REVIEW.md", bench.root / ".claude" / "settings.local.json",
                 bench.root.parent / "elsewhere" / "note.md"):
        assert bench.hook("PreToolUse", "Edit", {"file_path": str(free)}) == "", free
    bench.check_all()
    assert bench.hook("PreToolUse", "Edit", {"file_path": str(bench.root / "README.md")}) == ""


def test_fork_is_refused(bench):
    assert "inherits the orchestrator's context" in bench.dispatch("implementer", "sonnet", subagent_type="fork")
    assert bench.dispatch("implementer", "sonnet") == ""
    why = bench.hook("PreToolUse", "Agent", {"prompt": "anything", "subagent_type": "fork"})
    assert "inherits the orchestrator's context" in why


def test_other_dispatches_pass_and_are_not_recorded(bench):
    assert bench.dispatch("implementer", "sonnet") == ""
    before = len(bench.ledger())
    tool_input = {"prompt": "Run the test suite and report the summary line.", "model": "haiku"}
    assert bench.hook("PreToolUse", "Agent", tool_input) == ""
    bench.hook("PostToolUse", "Agent", tool_input, tool_response={"agentId": "v1", "resolvedModel": "claude-haiku-5-5"})
    assert len(bench.ledger()) == before


def test_final_reviewer_waits_for_every_task(bench):
    one_round(bench, "PASS")
    assert "Task(s) 1, 2" in bench.dispatch("final-reviewer", "opus")          # Task 1 passed but is unchecked
    second = "### Task 2: [ ] Second thing"
    assert bench.dispatch("implementer", "sonnet", second) == ""
    bench.result("2", "DONE")
    assert bench.dispatch("task-reviewer", "sonnet", second) == ""
    bench.result("2", "PASS")
    bench.check_all()
    assert bench.dispatch("final-reviewer", "opus") == ""
    assert bench.ledger()[-1]["role"] == "final-reviewer"


def test_override_waives_one_refusal_and_is_recorded(bench):
    assert bench.dispatch("implementer", "sonnet") == ""
    bench.result("1", "DONE")
    assert bench.dispatch("implementer", "sonnet") != ""
    assert bench.run("override", CHANGE, "user: the reviewer is skipped for this docs-only Task").returncode == 0
    assert bench.dispatch("implementer", "sonnet") == ""
    kinds = [e["kind"] for e in bench.ledger()]
    assert kinds.count("waived") == 1 and kinds.count("refused") == 1
    bench.result("1", "DONE")
    assert bench.dispatch("implementer", "sonnet") != ""                       # used up


def test_a_different_model_than_asked_is_a_deviation(bench):
    assert bench.dispatch("implementer", "sonnet", resolved="claude-haiku-5-5") == ""
    assert bench.ledger()[-1]["deviation"] == "asked for sonnet but claude-haiku-5-5 ran"
    report = bench.run("report", CHANGE).stdout.decode()
    assert "model deviations: 1" in report and "dispatches without a result: 1" in report


def test_subagent_stop_stores_the_transcript(bench):
    assert bench.dispatch("implementer", "sonnet") == ""
    bench.hook("SubagentStop", agent_id="agent1", agent_transcript_path="C:/t/agent1.jsonl")
    assert bench.ledger()[-1]["transcript"] == "C:/t/agent1.jsonl"


def test_unreadable_dispatch_is_refused_not_guessed(bench):
    text = bench.prompt("implementer").replace(str(bench.folder / "design.md"), "design.md")
    assert "the change cannot be read" in bench.hook("PreToolUse", "Agent", {"prompt": text, "model": "sonnet"})
    text = bench.prompt("implementer").replace("### Task 1:", "### Step one:").replace("`1`", "`first`")
    assert "the Task number cannot be read" in bench.hook("PreToolUse", "Agent", {"prompt": text, "model": "sonnet"})


def test_a_broken_hook_input_lets_the_call_pass_and_leaves_a_trace(bench):
    done = bench.run("hook", stdin="not json")
    assert done.returncode == 0 and done.stdout == b""
    assert "JSONDecodeError" in bench.errors.read_text("utf-8")


def test_note_and_report(bench):
    assert bench.dispatch("implementer", "sonnet") == ""
    assert bench.run("note", CHANGE, "prompt carries a paragraph outside the template").returncode == 0
    report = bench.run("report", CHANGE).stdout.decode()
    assert "layer-2 observations (record only): 1" in report and "outside the template" in report
    assert "Task 1: implementer/sonnet:?" in report


def test_changes_folder_is_found_without_settings(tmp_path):
    """No SUPERVISOR_* variables: the root is CLAUDE_PROJECT_DIR, the changes are openspec/changes or <branch>/openspec/changes."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("SUPERVISOR_")}
    for layout in ("plain", "workspace"):
        root = tmp_path / layout
        (root / ".git").mkdir(parents=True)
        (root / ".git" / "HEAD").write_text("ref: refs/heads/feature-x\n", "utf-8")
        changes = root / "openspec" / "changes" if layout == "plain" else root / "feature-x" / "openspec" / "changes"
        (changes / CHANGE).mkdir(parents=True)
        (root / "other" / "openspec" / "changes").mkdir(parents=True)         # another branch's workspace
        (changes / CHANGE / "supervisor-ledger.json").write_text("[]", "utf-8")
        done = subprocess.run([sys.executable, str(SCRIPT), "status"], capture_output=True,
                              env={**env, "CLAUDE_PROJECT_DIR": str(root), "PYTHONIOENCODING": "utf-8"})
        assert CHANGE in done.stdout.decode("utf-8"), layout


def test_other_task_header_forms_are_read(bench):
    """The plan may put the box before the name, or write the Task as a list item."""
    (bench.folder / "tasks.md").write_text(
        "### [x] Task 1: First\n\n- [ ] **Step 1: do it**\n\n- [ ] **Task 2: Second**\n\n### Task 3: no box\n", "utf-8")
    assert bench.dispatch("implementer", "sonnet", "### [ ] Task 1: First") == ""
    assert bench.ledger()[-1]["task"] == "1"
    status = bench.run("status").stdout.decode("utf-8")
    assert "Task 1 [x]" in status and "Task 2 [ ]" in status and "Task 3" not in status
    assert bench.dispatch("implementer", "sonnet", "- [ ] **Task 2: Second**") == ""
    assert bench.ledger()[-1]["task"] == "2"


def test_templates_have_the_two_extra_placeholders():
    """Global Constraints and the preamble path are placeholder values, so layer 2 does not see them as hand-added text."""
    for name in ("implementer.md", "task-reviewer.md"):
        text = (SKILL / name).read_text("utf-8")
        assert "{GLOBAL_CONSTRAINTS}" in text and "{PREAMBLE_PATH}" in text, name
        assert "{GLOBAL_CONSTRAINTS}\n- **TASK_BODY**" in text, name      # before TASK_BODY: the Task header is read after it
    assert "{PREAMBLE_PATH}" in (SKILL / "final-reviewer.md").read_text("utf-8")


def test_task_names_as_written_in_tasks_md_are_accepted(bench):
    assert bench.dispatch("implementer", "sonnet") == ""
    assert "recorded Task 1 implementer DONE" in bench.result("Task 1", "DONE")
    assert bench.dispatch("task-reviewer", "sonnet") == ""
    assert "recorded Task 1 task-reviewer PASS" in bench.result("t1", "PASS")
    header = "### Revision 1 - Task 1: [ ] Blocking issues of final review round 1"
    assert bench.dispatch("implementer", "sonnet", header) == ""
    assert "recorded Task R1T1 implementer DONE" in bench.result("Revision 1 - Task 1", "DONE")
    assert bench.dispatch("task-reviewer", "sonnet", header) == ""
    assert "recorded Task R1T1 task-reviewer PASS" in bench.result("revision 1 - task 1", "PASS")


def test_final_review_result_is_registered(bench):
    for task, header in (("1", "### Task 1: [ ] First thing"), ("2", "### Task 2: [ ] Second thing")):
        assert bench.dispatch("implementer", "sonnet", header) == ""
        bench.result(task, "DONE")
        assert bench.dispatch("task-reviewer", "sonnet", header) == ""
        bench.result(task, "PASS")
    bench.check_all()
    assert bench.dispatch("final-reviewer", "opus") == ""
    assert bench.ledger()[-1]["task"] == "FINAL"
    assert "has no result yet" in bench.dispatch("final-reviewer", "opus")       # round 2 waits for round 1's verdict
    refused = bench.run("result", CHANGE, "FINAL", "PASS")
    assert refused.returncode == 1 and b"APPROVED" in refused.stdout
    assert "recorded final-reviewer CHANGES_REQUESTED" in bench.result("final", "CHANGES_REQUESTED")
    assert bench.dispatch("final-reviewer", "opus") == ""
    bench.result("FINAL", "APPROVED")
    report = bench.run("report", CHANGE).stdout.decode("utf-8")
    assert "dispatches without a result: 0" in report
    assert "final-reviewer/opus:CHANGES_REQUESTED" in report and "final-reviewer/opus:APPROVED" in report


def layer2(bench: Bench, tmp_path: Path, data: dict, answer: dict | None, **env) -> list[dict]:
    """Run the layer-2 launcher on one hook input with a stand-in for `claude`; returns its ledger entries."""
    fake = tmp_path / "fake_claude.py"
    body = ("import json, sys\n"
            f"open(r'{tmp_path / 'called.txt'}', 'a', encoding='utf-8').write(' '.join(sys.argv[1:]) + '\\n' + sys.stdin.buffer.read().decode('utf-8'))\n"
            f"print({json.dumps(json.dumps(answer))})\n") if answer is not None else "raise SystemExit(3)\n"
    fake.write_text(body, "utf-8")
    done = subprocess.run([sys.executable, str(LAYER2)], input=json.dumps(data).encode("utf-8"), capture_output=True,
                          env={**bench.env, "SUPERVISOR_CLAUDE": f"{sys.executable}|{fake}", **env})
    assert done.returncode == 0 and done.stdout == b"", done.stderr.decode()
    path = bench.folder / "supervisor-ledger.json"
    return [e for e in json.loads(path.read_text("utf-8")) if e["kind"] == "layer2"] if path.exists() else []


def test_layer2_launcher_records_the_model_that_ran(bench, tmp_path):
    dispatch = {"hook_event_name": "PreToolUse", "tool_name": "Agent",
                "tool_input": {"prompt": bench.prompt("implementer"), "model": "sonnet"}}
    answer = {"modelUsage": {"claude-opus-5-5": {}}, "total_cost_usd": 0.4, "duration_ms": 31000, "is_error": False}
    rows = layer2(bench, tmp_path, dispatch, answer)
    assert (rows[-1]["models"], rows[-1]["error"], rows[-1]["what"]) == (["claude-opus-5-5"], "", "dispatch implementer Task 1")
    called = (tmp_path / "called.txt").read_text("utf-8")
    assert "--model claude-opus-5-5" in called and "layer2.md" in called and "# Implementer Subagent Prompt" in called
    result = {"hook_event_name": "PreToolUse", "tool_name": "PowerShell",
              "tool_input": {"command": f"python main\\openspec\\supervisor\\supervisor.py result {CHANGE} 1 DONE"}}
    rows = layer2(bench, tmp_path, result, {"modelUsage": {"claude-sonnet-5-5": {}}, "total_cost_usd": 0.1})
    assert rows[-1]["what"] == "result 1 DONE" and "asked for claude-opus-5-5" in rows[-1]["error"]
    report = bench.run("report", CHANGE).stdout.decode("utf-8")
    assert "layer-2 runs with the model recorded: 2" in report and "claude-opus-5-5, claude-sonnet-5-5" in report
    assert "failed: 1" in report


def test_layer2_launcher_ignores_everything_else_and_never_fails(bench, tmp_path):
    answer = {"modelUsage": {"claude-opus-5-5": {}}}
    for data in ({"hook_event_name": "PreToolUse", "tool_name": "Agent", "tool_input": {"prompt": "look around"}},
                 {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "git status"}},
                 {"hook_event_name": "PreToolUse", "tool_name": "Bash", "agent_id": "a1",
                  "tool_input": {"command": f"python supervisor.py result {CHANGE} 1 DONE"}},
                 {"hook_event_name": "PreToolUse", "tool_name": "Bash",
                  "tool_input": {"command": "python supervisor.py result no-such-change 1 DONE"}}):
        assert layer2(bench, tmp_path, data, answer) == []
    mine = {"hook_event_name": "PreToolUse", "tool_name": "Bash",
            "tool_input": {"command": f"python supervisor.py result {CHANGE} 1 DONE"}}
    assert layer2(bench, tmp_path, mine, answer, SUPERVISOR_LAYER2="1") == []    # a call made by the layer-2 run itself
    assert not (tmp_path / "called.txt").exists()
    rows = layer2(bench, tmp_path, mine, None)                                   # the program fails: recorded, not raised
    assert rows[-1]["models"] == [] and rows[-1]["error"]
