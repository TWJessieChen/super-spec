# Context Checkpoint

**Purpose.** Phases 1–3 are dialogue with the user, and that dialogue fills the orchestrator's context before the long unattended part of the run begins. After the planning commit, everything Phases 4–6 need is on disk (`openspec/changes/<name>/` + git), and `flows/resume-detection.md` rebuilds the position from it. The checkpoint asks there, once, whether the user wants to `/clear` and start Phase 4 in a fresh context with `/super-spec <name>`. This is the workflow's handoff/pickup: the change directory is the handoff file, resume detection is the pickup.

The checkpoint never clears anything itself — `/clear` is a user command. It only asks, and on request stops and says that a clear is safe now.

**There is exactly one checkpoint.** Phases 4 and 5 run through without stopping: they are the part meant to run unattended, and they already isolate their work in fresh subagents (or a Workflow run).

---

## When this flow is entered

Only from `phases/03-plan.md`, after the planning commit and the Phase-3 todo update (boundary Phase 3 → Phase 4). A resume after `/clear` lands in Phase 4, because `tasks.md` has `- [ ]` items.

Do not enter it from anywhere else, and do not tell the user a clear is safe at any other point. In particular, these hold state that exists only in the conversation:

- **Inside a native Phase-4 Task**: `failCount`, `reviewRound`, `lastGatingIssues` and `fixedClasses`; a clear restarts the Task from zero.
- **While an ultracode Workflow is running or paused**: `runId`, the HEAD fingerprint, and any decision not yet materialized (`flows/ultracode-apply.md` §5).
- **Phase 1 before HARD-GATE A**: the design (Phase 1 writes no files), and a recorded ultracode preference.
- **Phase 2 before `proposal.md` is written**: the HARD-GATE B / B2 answers.
- **Phase 5 while a round runs**: the reviewer dispatch is not preserved; the round would be re-run.

## Skip conditions

Continue straight to Phase 4, without asking, when either holds:

- The invocation carried `--no-checkpoint`.
- The user already said in this conversation to skip the checkpoint for this run.

## Steps

1. **Clean tree check.** Run `git status --porcelain --untracked-files=no`. If it is not empty, do **not** ask: something that should have been committed was not, and pre-flight §3 would refuse the resume. Report the output and continue to Phase 4 in the current context.
2. **Todo.** Leave the list as Phase 3 left it: `Phase 3 · Plan tasks` is `completed`, `Phase 4 · Apply tasks` is `pending`. On resume, `flows/todo-tracking.md` initialization re-syncs from disk, whether or not the list survived the clear.
3. **Ask** (AskUserQuestion; the user is present — Phases 1–3 just ended with their approvals):
   > "Planning is committed. Phase 4 (apply) and Phase 5 (final review) run next without stopping. Start them with a fresh context?"
   - **Clear first (Recommended)** — "Stop here; you run /clear, then /super-spec <name>. Phase 4 starts in a fresh context."
   - **Continue here** — "Go straight into Phase 4 in this context."

4. **Clear first** → output exactly, then end the turn (`/clear` is a user command; the workflow cannot run it):

   ```
   Paused at the context checkpoint. All state is in openspec/changes/<name>/ and git.
   Run /clear, then /super-spec <name> — it resumes at Phase 4.
   ```

   If a `handoff.md` exists at the repo root, add one more line: `handoff.md is older than this checkpoint and does not know about <name>: resume with /super-spec <name>, not /pickup (or rewrite it with /handoff first).` The checkpoint never writes or edits `handoff.md` itself.

   **Continue here** → continue to Phase 4.
