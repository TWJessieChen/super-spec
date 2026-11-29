# Dispatch supervisor (optional)

A supervisor that is separate from the orchestrator. Claude Code runs it as hooks, so the orchestrator cannot skip
it or talk it round. It answers three questions the orchestrator cannot be trusted to answer about itself:

1. Is the Phase 4 / Phase 5 dispatch order being followed?
2. Did each dispatch go to the model the rules name?
3. Is each agent freshly started, with nothing but its role template — no reused agent, no fork, no extra context?

It is **off by default**. Nothing in the six phases needs it; a project turns it on by installing the hooks below.

## Two layers

| | Layer 1 — `supervisor/supervisor.py` | Layer 2 — `supervisor/layer2_run.py` + `supervisor/layer2.md` |
|---|---|---|
| What it is | A script. Mechanical rules. | A separate headless Claude run (`claude -p`, Opus by default). Judgment. |
| Blocks? | **Yes** — a wrong call is refused before it runs. | **No** — it only writes notes to the ledger. |
| Checks | Role and model of every implementer / task-reviewer dispatch (the Mode's model; a fresh `opus` agent after 2 consecutive FAILs; ask the user after 3; reviewer always `sonnet`); the previous result is registered before the next dispatch; no `fork`; no follow-up `SendMessage` to an earlier agent; the orchestrator does not edit product files while Tasks are open; the final reviewer waits until every Task has a PASS, and a second final review waits for the first one's verdict. | The dispatch prompt is the template plus placeholder values and nothing else; the registered result matches what the subagent really reported; the phase gates before the first dispatch and before the final review. |
| Cost | A few milliseconds per tool call. | About 20 s and one Opus request per dispatch and per registered result. |

Layer 1 records, for every dispatch, the model that really ran (`resolvedModel`), and layer 2 records the model that
really answered its own check — so "it ran on the right model" is a recorded fact, not a claim.

## Install (per project, local, never committed)

1. Copy `supervisor/hooks.example.json` into the project's `.claude/settings.local.json` (merge with what is there)
   and replace `<SKILL_DIR>` with the absolute path of this skill's folder, written with forward slashes. Leave out
   the three `layer2_run.py` entries to run layer 1 only.
2. Make sure `.claude/settings.local.json` is not tracked (`.git/info/exclude`).
3. Requirements: `python` on PATH; for layer 2 also the `claude` command, logged in. A path with spaces is not
   supported for the layer-2 note command.

The scripts find the project by themselves: the repository root is `CLAUDE_PROJECT_DIR` (set by Claude Code for
hooks) or the current directory, and the changes are in `<root>/openspec/changes`, or in
`<root>/<branch>/openspec/changes` when the project keeps its artifacts in an untracked workspace folder. To
override: `SUPERVISOR_ROOT`, `SUPERVISOR_CHANGES`, `SUPERVISOR_FREE` (extra top-level folders or file names the
orchestrator may edit while Tasks are open, separated by commas), `SUPERVISOR_LAYER2_MODEL`.

`python <SKILL_DIR>/supervisor/supervisor.py status` shows the active changes and who must do the next dispatch of
each open Task. Tests: `python -m pytest supervisor/test_supervisor.py -q` from the skill's folder.

## What the orchestrator does when it is installed

A change becomes active at its first implementer dispatch. The change, the Task and the role are read from the
dispatch prompt, the Mode from `proposal.md` — the orchestrator declares nothing except the result of each dispatch:

```
python <SKILL_DIR>/supervisor/supervisor.py result <change> <task> DONE | BLOCKED | VERIFY_FAIL     (implementer)
python <SKILL_DIR>/supervisor/supervisor.py result <change> <task> PASS | FAIL                      (task-reviewer)
python <SKILL_DIR>/supervisor/supervisor.py result <change> <task> USER_ONE_MORE                    (the user allowed one more round after the cap)
python <SKILL_DIR>/supervisor/supervisor.py result <change> FINAL APPROVED | CHANGES_REQUESTED | NEEDS_DESIGN_UPDATE
```

`<task>` is `3`, `T3`, `R1T2`, `"Task 3"` or `"Revision 1 - Task 2"`. Register each result as soon as it is known
(for an implementer: `VERIFY_FAIL` when the per-task verification command fails, otherwise `DONE`); the next
dispatch of that Task is refused until it is registered.

Rules for the orchestrator:

- **A refusal is not an obstacle to work around.** Do what the refusal text says (register the result, use the
  named model, dispatch a fresh agent, ask the user).
- **Never run `override` on your own judgment.** `supervisor.py override <change> "<the user's reason>"` waives one
  refusal and exists only for when the **user** says a refusal is wrong. It is recorded in the ledger.
- Task headers in `tasks.md` carry their status box — `### Task N: [ ] <title>` (also read: `### [ ] Task N: …`,
  `- [ ] **Task N: …**`). A Task without a box is not tracked by the open-Task rules.
- Put the numbers of `supervisor.py report <change>` in the archive summary: dispatches, refusals, waived refusals,
  model deviations, layer-2 notes, and the model and cost of the layer-2 runs.

## The ledger

`<changes>/<name>/supervisor-ledger.json`, next to the change's other artifacts; it moves with the change at
archive time, and `report` still finds it there. Entries: `dispatch` (role, Task, model asked, model that ran, agent
id, result, transcript path), `refused`, `waived`, `override`, `user`, `note` (layer 2), `layer2` (one per layer-2
run: models, cost, error). A bug in a hook never stops the work: the call passes and one line goes to
`supervisor-errors.log` beside the changes folder.

## Limits

- It supervises the native engine's Agent dispatches. With the `ultracode` engine the Workflow script already
  enforces the dispatch rules in code, and its agents are not started through the Agent tool.
- Layer 2 judges from the prompt and the files on disk; it does not see the orchestrator's conversation.
- Layer 2 uses the account's Claude usage: one request of roughly 40k input tokens per check.
