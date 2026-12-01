# Context Checkpoint

**Purpose.** A long run fills the orchestrator's context: Phases 1–3 are dialogue, and the native Phase-4 loop re-Reads `phases/04-apply.md` and receives reviewer results for every Task. Everything the next step needs is already on disk (`openspec/changes/<name>/` + git), and `flows/resume-detection.md` rebuilds the position from it. A checkpoint stops at a boundary where nothing lives only in the conversation, so the user can `/clear` and resume with `/super-spec <name>` in a fresh context. This is the workflow's handoff/pickup: the change directory is the handoff file, resume detection is the pickup.

The checkpoint never clears anything itself — `/clear` is a user command. It only stops and says that a clear is safe now.

---

## When this flow is entered

Only from these call sites:

| Call site | Boundary | Resume lands at |
|---|---|---|
| `phases/03-plan.md`, after the planning commit and the Phase-3 todo update | Phase 3 → Phase 4 | Phase 4 (`tasks.md` has `- [ ]` items) |
| `phases/04-apply.md` §5, all Tasks `- [x]` (native engine) | Phase 4 → Phase 5 | Phase 5 round 1 |
| `flows/ultracode-apply.md` §4, `{completed: true}` after the truth-source check | Phase 4 → Phase 5 | Phase 5 round 1 |
| `phases/04-apply.md` §5, native engine, Tasks remain, and 3 Tasks have completed in this conversation since Phase-4 entry or the last checkpoint | between two Tasks | Phase 4, next `- [ ]` Task |

## Never checkpoint here

These points hold state that exists only in the conversation. Do not stop at them, and do not tell the user a clear is safe:

- **Inside a native Task** (between dispatch and §4): `failCount`, `reviewRound`, `lastGatingIssues` and `fixedClasses` are conversation-only; a clear restarts the Task from zero.
- **While an ultracode Workflow is running or paused**: `runId` and the HEAD fingerprint are conversation-only, and an unmaterialized decision would be lost (`flows/ultracode-apply.md` §5).
- **Phase 1 before HARD-GATE A**: the design exists only in the conversation (Phase 1 writes no files), and so does a recorded ultracode preference.
- **Phase 2 before `proposal.md` is written**: the HARD-GATE B / B2 answers are not on disk yet.
- **Phase 5 while a round runs**: the reviewer dispatch is not preserved; the round would be re-run.

## Skip conditions

Continue straight to the next step, without stopping, when any of these holds:

- The invocation carried `--no-checkpoint` (for unattended runs). The flag is per invocation: a resumed run without it stops at checkpoints again.
- The user already said in this conversation to skip checkpoints for this run.

## Steps

1. **Clean tree check.** Run `git status --porcelain --untracked-files=no`. If it is not empty, do **not** checkpoint: something that should have been committed was not, and pre-flight §3 would refuse the resume. Report the output and continue in the current context.
2. **Todo.** Leave the list as the calling step left it. The finished phase or Task is already `completed` and the next item is still `pending`; on resume `flows/todo-tracking.md` initialization re-syncs from disk, whether or not the list survived the clear.
3. **Stop** and output exactly, then end the turn:

   ```
   Context checkpoint: <boundary>. All state is in openspec/changes/<name>/ and git.
   To continue with a fresh context: /clear, then /super-spec <name>
   To continue in this context: say "continue".
   ```

   `<boundary>` = `Phase 3 done, Phase 4 next` / `Phase 4 done, Phase 5 next` / `Task <N> done, Task <M> next`.

4. **On "continue"** → return to the call site and proceed to its next step. For the between-Tasks checkpoint, reset the 3-Task count.
