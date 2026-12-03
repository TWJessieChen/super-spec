# Phase 2 — Propose

> **Todo:** mark `Phase 2 · Write proposal & spec deltas` `in_progress` (see `flows/todo-tracking.md`). It stays `in_progress` through HARD-GATE B / B2 / B3 — mode, engine and release level are user gates.

## HARD-GATE B — Mode Selection

Use AskUserQuestion to ask:
> "Choose mode for this change:
>  - **TDD (Sonnet)**: write failing test first, then code (full discipline); implementer runs on Sonnet — the default, cheaper option
>  - **TDD (Opus)**: same TDD discipline, but the implementer runs on Opus — use for harder changes where stronger implementation reasoning is worth the cost
>  - **Simple**: skip new tests, but existing tests must still pass"

Record the answer. The TDD/Simple part is the **discipline**; the parenthetical is the **implementer model**. Both `TDD (Sonnet)` and `TDD (Opus)` carry identical TDD discipline — they differ only in which model implements each Task in Phase 4.

## HARD-GATE B2 — Engine Selection

Immediately after the mode answer, settle the **execution engine** (orthogonal to mode — mode is discipline × implementer model; engine is *how Phase 4 dispatches*).

**Determine the default:**
- Invocation had `--ultra`, OR the user explicitly asked for ultracode/Workflow during Phase 1 (see `phases/01-brainstorm.md`) → default = `ultracode`.
- Otherwise → default = `native`.
- **Override:** if pre-flight's check 4 announced the Workflow tool unavailable, the default is `native` regardless of the above (this precedence resolves the two rules; the gate still offers `ultracode` — the choice persists in `proposal.md` and simply falls back to native at Phase 4 entry in sessions where the tool is missing).

**Derive the agent-model table automatically** — it follows super-spec's existing assignment logic and is NOT a user choice (the engine splits the work across agents; models stay governed by Mode):
- `implementer`: from the Mode parenthetical — `TDD (Sonnet)` → `sonnet`, `TDD (Opus)` → `opus`, `Simple` → `inherit`
- `implementer (3rd dispatch after 2 consecutive FAILs)`: `opus` (fixed escalation rule)
- `task-reviewer`: `sonnet` (fixed)
- `git-ops (checkbox fold-in / amend) + verification command runner`: `haiku` (fixed)
- Phase-5 panel roles (used in round 1 when depth is Deep, or Standard above the size threshold in `flows/ultracode-review.md`): `final-lens ×3` = `sonnet`, `final-reviewer (holistic lens / sole reviewer)` = `opus`, `final-skeptic` = `sonnet`, `final-judge` = `sonnet` (all fixed)

**Ask** (use AskUserQuestion; put the default first):
> "Choose execution engine for Phase 4:
>  - **native**: orchestrator dispatches each Task's implementer/reviewer one by one (current behavior, the default)
>  - **ultracode**: the Task loop runs as a deterministic Workflow script that splits the work — one fresh implementer + reviewer agent per Task from tasks.md; severity routing, FAIL counting, and model escalation become code paths; supports journal-based resume. Dispatch count (and cost) is roughly the same as native. Agent models (auto-derived from Mode): <show the derived table>"

Even when the default is `ultracode` (pre-answered via `--ultra` or Phase 1), still show the derived model table in the question — cost/model transparency is not skippable. Do NOT silently enable ultracode from session state alone.

Record the engine answer; the derived table is written into `proposal.md` below.

## HARD-GATE B3 — Release level (every change; discuss with the user)

The repo owner wants the version level of **every** change discussed with them up front, not decided silently at archive. Skip this gate only when `openspec/release.md` says `scheme: none`.

1. **Suggest** a level from what Phase 1 settled, with a one-line reason:
   - **major**（大改動）— breaking or sweeping change: removes or changes existing behavior users rely on, incompatible API / data / config, a large rework. e.g. `1.4.2 → 2.0.0`
   - **minor**（新功能）— a new capability, existing behavior keeps working. e.g. `1.0.0 → 1.1.0`
   - **patch**（修正）— a fix, or internal work with no new capability. e.g. `1.0.0 → 1.0.1`
2. Show the current version when it can be read (`openspec/release.md` → its `version_sources`; none yet → "first release will be `1.0.0`"), and what this change would become.
3. **Ask** (AskUserQuestion; suggested level first, each option with its example):
   > "這次的變更要壓哪一級版本？ / Which version level is this change?
   >  - **major** — 大改動（例：1.4.2 → 2.0.0）
   >  - **minor** — 新功能（例：1.0.0 → 1.1.0）
   >  - **patch** — 修正（例：1.0.0 → 1.0.1）
   >  - **none** — 這次不發版（純文件或內部調整）"
4. If the user disagrees with your suggestion, take their answer — do not argue more than once. When `scheme: project` uses a non-semver rule, still ask, and say in one line how the project's rule maps the level.

Record the answer; it is written into `proposal.md` as `## Release` below. Phase 6 (`flows/release.md` §3b) uses it as the level and only re-confirms.

## Derive change name

If the user already supplied an explicit `<name>` in the `/super-spec <name>` invocation, use it verbatim — do not re-derive or re-confirm. Otherwise, propose a kebab-case name from the brainstorming conversation (e.g., "add user auth" → `add-user-auth`) and ask the user to confirm or suggest a different name.

## Pre-commit absorb — neutralize superpowers spec residue

Before creating the change directory, clean up artifacts brainstorming may have produced despite Phase 1 overrides. Each step is a no-op if its trigger is absent. **All git commands in this section must be delegated to a haiku Agent subagent** (same rule as Phase 3's absorb) — describe the full conditional logic in the subagent prompt and have it report the result.

**A. Rogue commit at HEAD.** Check `git show --name-only --format= HEAD`. If every path lies under `docs/superpowers/specs/`:

```
PARENT=$(git rev-parse HEAD~1)
git reset --soft "$PARENT"
git reset HEAD -- docs/superpowers/specs/
rm -rf docs/superpowers/specs/
```

If the rogue commit also touched files **outside** `docs/superpowers/specs/`, do NOT absorb — halt and report (warrants human judgement).

**B. Staged residue.** If `git diff --cached --name-only docs/superpowers/specs/` is non-empty: `git reset HEAD -- docs/superpowers/specs/ && rm -rf docs/superpowers/specs/`.

**C. Untracked residue.** If `ls docs/superpowers/specs/ 2>/dev/null` is non-empty: `rm -rf docs/superpowers/specs/`.

**D. Empty parent cleanup.** `rmdir docs/superpowers 2>/dev/null` (errors if non-empty — fine).

After A–D, neither `git status --porcelain docs/superpowers/` nor `git log -1 --format=%s` may reference `docs/superpowers/specs/`. Otherwise halt and report.

## Create the change directory

Run: `openspec new change <name>`

## Write `proposal.md`

Path: `openspec/changes/<name>/proposal.md`

Structure: see `templates/proposal.md`. Fill in `## What` and `## Why` from the brainstorming conversation; set `## Mode` to the choice from HARD-GATE B; set `## Engine` to the choice from HARD-GATE B2; set `## Release` to the level from HARD-GATE B3 with its one-line reason (omit the section when the gate was skipped). When Engine is `ultracode`, also write the `## Ultracode Agent Models` table (as confirmed/overridden at the gate); when `native`, omit that table entirely.

Set `## Review Depth` to `auto` unless the user explicitly asked for a depth during brainstorming ("review this deeply", "just a quick check") — then write `Deep` / `Standard` / `Quick`. `auto` is resolved at Phase 5 from the paths the change actually touches; see `phases/05-final-review.md` section 3. Do not add a gate for this.

## Write `design.md`

Path: `openspec/changes/<name>/design.md`

Structure: see `templates/design.md`. Fill in from the design content delivered in the brainstorming skill's final message (no spec file exists — the design lives in the conversation).

**`## Verification` is required.** These are the commands the orchestrator runs itself as machine gates — after every implementer commit (Per-task), and before the final review (Full, then Run) — so reviewers get evidence instead of a claim that it works. **Run** is the one that actually starts the app and drives the spec-delta scenarios; unit tests do not count as Run. Fill it in this order:
1. Commands named in the design or the brainstorming conversation.
2. For Run: a project verify skill (`ls .claude/skills/verify*/SKILL.md` — nearest to the touched code wins) → write `skill:<name>`.
3. Commands documented in the repo: `CLAUDE.md`, `REVIEW.md`, `README`, CI workflow files, `package.json` scripts, `Makefile`, Gradle tasks (`./gradlew testDebugUnitTest`, `./gradlew assembleRelease`), etc.
4. If none of these gives a usable command, ask the user once (AskUserQuestion, free text allowed): "Which command should verify each Task, which verifies the whole change, and how do we start the app and click through it? (`none` is fine for any of them)".
5. **Red proof** — only if this change implements an `[Enforce]` item from `openspec/backlog.md` (the brainstorm named it, or the change adds the lint / test / type the item describes): write `Red proof:` from the item's `prove_red_on` — the commit that still has the mistake, and the command that runs the new check. If `prove_red_on` points at a case file, take the commit from its `range` end. If `prove_red_on` says `lesson … — none in this project yet`, use `fixture:<path>` (see `templates/design.md`) and add the fixture file to `## File Structure`. Otherwise no usable commit → ask the user for one; without it the check cannot be trusted, so say so in `proposal.md` `## Why`.
6. **Formal** — only if a project formal verification skill exists (`ls .claude/skills/formal-*/SKILL.md`) and the files it says it covers overlap the design's `## File Structure`: write its command as the `Formal:` line.

Per-task should be fast (seconds to a couple of minutes: targeted tests, lint, compiling the touched module); Full may be slow (full build + full test suite); Run may need an emulator or device. `(none)` is a valid answer for any of them — the workflow then skips that gate and the archive commit says so. For Run, write the reason with it (`(none): library with no runnable entry point`), so a reviewer knows the scenarios were checked by reading only.

## Write spec deltas

Path: `openspec/changes/<name>/specs/<capability>/spec.md` — one file per affected capability.

Structure: see `templates/spec-delta.md`. Derive the requirements and scenarios from the approved design: every behavior the change adds, modifies, or removes gets a `### Requirement:` with at least one `#### Scenario:`. These deltas are the change's acceptance criteria (the final-reviewer walks them) and are what `openspec archive` later merges into `openspec/specs/` — without them the archive updates nothing.

After writing, run `openspec validate <name> --strict`. If validation fails, fix the deltas before continuing. (If the installed CLI version lacks this subcommand, note that and continue.)

→ **Todo:** mark `Phase 2 · Write proposal & spec deltas` `completed`. Continue to Phase 3. (No commit here — Phase 3 commits proposal, design, spec deltas, and tasks together as one planning commit.)
