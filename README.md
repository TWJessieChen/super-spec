# super-spec

Single-entry slash command that orchestrates a non-trivial change end-to-end through:

```
brainstorm → propose → plan → apply (per-task subagent + verification gate + review) → final review (rounds, depth by risk) → archive
```

All artifacts live in `openspec/changes/<name>/`. Defaults: TDD mode is offered, no merge / push / PR.

## Trigger

```
/super-spec [--ultra] [--no-checkpoint] [<name | short description>]
/super-spec lessons [record | import | harvest | push]
/super-spec maintain-verify
```

- No argument → asks what you want to build
- New `<name>` → starts at brainstorm
- Existing `<name>` → resumes from current state
- `--ultra` → pre-answers the Phase-2 engine gate with `ultracode` (see "Execution engines" below)
- `--no-checkpoint` → skip the Phase 3 → 4 context-checkpoint question in this invocation (for unattended runs; see "Context checkpoints" below)
- `lessons …` → record / import / harvest / push platform lessons (`flows/lessons.md`, see "Platform lessons" below)
- `maintain-verify` → refresh the project verify skill's feature map (`flows/maintain-verify.md`)

## Dependencies

Required on every machine that runs this skill:

| Dependency | Install |
|---|---|
| `openspec` CLI | `npm i -g @openspec/cli` (see https://openspec.dev) |
| `superpowers` plugin | Claude Code plugin manager — provides `superpowers:brainstorming`, `superpowers:writing-plans`, etc. |
| `code-review` skill | Built-in to Claude Code — no install needed |
| `security-review` command | Built-in to Claude Code — used by the final review at Standard / Deep depth; the reviewer does the analysis itself if it is unavailable |

The skill checks `openspec --version` at startup and halts with install instructions if missing. Plugin presence is **not** pre-checked; a missing plugin surfaces as a clear error when its skill is first invoked.

## Project requirements

The current project must have `openspec/` initialized. If not, the skill will offer to run `openspec init`.

The skill works on whatever git branch is currently checked out — it does **not** create a new branch. All commits go on the current branch.

The skill refuses to start if there are tracked-file changes (modified or staged). Untracked files are allowed and do not block startup.

Recommended: a `REVIEW.md` at the repo root (or `openspec/REVIEW.md`) with the project's failure modes, diff-triggered checks, `sensitive_paths`, `quick_paths` and `skip_paths`. Every reviewer reads it — from the commit before the change started, never from the change itself. Pre-flight offers to create one from `templates/REVIEW-rules.md` or the Android example `examples/REVIEW.android.md`. Without it, reviewers use generic rules only and no change is ever classified Deep automatically.

Recommended: a project verify skill at `.claude/skills/verify/` that starts the app and drives its user-facing flows. Final review's Run gate uses it (`design.md` → `Run: skill:verify`). Pre-flight offers to create one from `examples/verify-skill.android/`.

Optional: steward rules at `.claude/skills/steward/` — what a PR watch (`/steward`) may and may not fix. Only needed if you open pull requests through `/super-spec ship`; that flow offers to create them from `examples/steward-skill.android/`.

Optional: a graphify knowledge graph at `graphify-out/`. When it exists, pre-flight refreshes its code part (`graphify update .`) and Phase 1 explores through it before sweeping the code; it is an index, so the real files are still opened before anything is decided, and it never goes into a subagent prompt (`flows/pre-flight.md` §8). super-spec never builds one and never commits it.

Optional: codegraph, a local code index exposed to Claude Code as an MCP server. `scripts/setup-codegraph.sh` (macOS / Linux / Git Bash) and `scripts/setup-codegraph.ps1` (Windows) install a pinned, reviewed version with telemetry off and wire it into Claude Code; add `--init` / `-Init` to also index the current project (`--local-only`, kept out of git). A clone cannot run scripts by itself, so pre-flight offers this install on a new change when `codegraph` is missing (`flows/pre-flight.md` §9). Bump the pinned version in both scripts only after reviewing the upstream diff.

Rule files — `REVIEW.md`, `CLAUDE.md`, anything under `.claude/` or `.github/`, `CODEOWNERS`, tracked git hooks — are protected: a change that edits one is always reviewed at Deep depth.

## Layout

```
super-spec/
├── SKILL.md                      # entry point — an INDEX ONLY; logic lives in the sibling files below
├── phases/
│   ├── 01-brainstorm.md
│   ├── 02-propose.md
│   ├── 03-plan.md
│   ├── 04-apply.md
│   ├── 05-final-review.md
│   └── 06-archive.md
├── flows/                        # non-linear paths
│   ├── pre-flight.md
│   ├── resume-detection.md
│   ├── context-checkpoint.md     # asks once after Phase 3 whether to /clear and resume with /super-spec <name>
│   ├── phase4-sweep.md           # Phase-4 entry sweep (superpowers residue purge, both engines)
│   ├── recover.md                # design revision loop (NEEDS DESIGN UPDATE, or "revisit design" at a round cap)
│   ├── todo-tracking.md          # visualized progress list
│   ├── ultracode-apply.md        # Phase 4 via Workflow engine (orchestrator side)
│   ├── ultracode-review.md       # Phase 5 multi-lens panel (orchestrator side)
│   ├── native-verify.md          # Phase 5 skeptic voting without the Workflow engine (Deep depth)
│   ├── escape.md                 # record a bug that got past review as an eval case
│   ├── enforcement-ladder.md     # where a recurring class gets fixed: structure → type → lint → test → REVIEW.md
│   ├── maintain-verify.md        # periodic pass that keeps the verify skill / feature map honest
│   ├── lessons.md                # record / import / harvest / push platform lessons (lessons/)
│   ├── supervisor.md             # optional dispatch supervisor: hooks that check dispatch order, model, agent freshness
│   ├── ship.md                   # optional, after archive, on request: push + open the PR, hand it to /steward; never merges
│   ├── release.md                # project version bump + bilingual release note at archive (or at merge: /super-spec release)
│   └── abort.md
├── supervisor/                   # the supervisor's scripts (off unless a project installs the hooks)
│   ├── supervisor.py             # layer 1: refuses a wrong dispatch, keeps the ledger
│   ├── layer2_run.py             # layer 2 launcher: a separate Opus run, record only; logs the model that ran
│   ├── layer2.md                 # what layer 2 checks
│   ├── hooks.example.json        # hooks to merge into a project's .claude/settings.local.json
│   └── test_supervisor.py
├── scripts/
│   ├── setup-codegraph.sh        # optional: install the pinned codegraph for Claude Code (macOS / Linux / Git Bash)
│   └── setup-codegraph.ps1       # same, Windows PowerShell
├── workflows/
│   ├── apply.js                  # static Workflow script for the ultracode Phase-4 Task loop
│   └── final-review.js           # static Workflow script for the Phase-5 panel
├── prompts/                      # subagent prompt templates
│   ├── _isolation-preamble.md    # shared by every prompt below
│   ├── implementer.md
│   ├── task-reviewer.md          # single per-task reviewer: spec compliance + code quality
│   ├── final-reviewer.md         # sole reviewer (native / below threshold); holistic lens (panel)
│   ├── final-lens-spec.md        # panel lens: spec-scenario walking
│   ├── final-lens-lifecycle.md   # panel lens: resource/lifecycle/threading
│   ├── final-lens-coherence.md   # panel lens: cross-task DRY / interface / gaps
│   ├── final-skeptic.md          # panel: adversarial verify of one gating issue
│   ├── final-judge.md            # panel: compose-only (verdict is read-only input)
│   ├── rule-skeptic.md           # tries to refute a proposed REVIEW.md check before it is added
│   └── archive-committer.md
├── templates/                    # artifact structures
│   ├── proposal.md
│   ├── design.md
│   ├── spec-delta.md             # openspec requirement deltas (merged into living spec at archive)
│   ├── review.md
│   ├── revision-block.md
│   └── REVIEW-rules.md           # project review rules template (copied into the user's repo as REVIEW.md;
│                                 #   not named REVIEW.md so it cannot collide with review.md on case-insensitive filesystems)
├── examples/
│   ├── REVIEW.android.md         # Android / AOSP lifecycle checklist as a REVIEW.md (diff-triggered checks)
│   ├── verify-skill.android/     # example project verify skill: adb install → launch → drive → screenshot/logcat
│   │   └── SKILL.md
│   └── steward-skill.android/    # example steward rules for a PR watch: small fixes only, what never to edit, flaky jobs
│       └── SKILL.md
├── lessons/                      # platform lessons that travel with super-spec (data; read only by flows/lessons.md + pre-flight §7)
│   ├── README.md                 # what a lesson is, entry format, privacy rule
│   ├── _common.md                # any project
│   └── android.md · aosp.md · unity.md
├── roadmap/                      # candidate future changes (NOT approved; discuss with the owner before implementing; never read at runtime)
│   ├── README.md                 # rules + index
│   └── 01-…10-*.md               # one file per candidate
├── evals/
│   └── README.md                 # how to re-score reviewer prompt changes against recorded escapes
└── README.md                     # this file
```

`SKILL.md` is an index: each phase/flow/template file is Read at the moment it is entered, never paraphrased from memory.

## Subagent model assignment

Model parameters use Agent-tool **aliases** (`sonnet` / `opus` / `haiku`), not pinned model IDs — aliases track the latest version automatically.

| Subagent | Model |
|---|---|
| implementer (TDD (Sonnet) mode) | `sonnet` |
| implementer (TDD (Opus) mode) | `opus` |
| implementer (Simple mode) | inherit (parent's model) |
| implementer (3rd dispatch after 2 consecutive FAILs) | escalated to `opus` regardless of mode |
| task-reviewer | `sonnet` |
| verification command runner / git-ops | `haiku` |
| final-reviewer | `opus` (`sonnet` at Quick depth) |
| final-skeptic (panel, or native-verify at Deep depth) | `sonnet` |
| archive-committer | `haiku` |
| Run gate runner (Phase 5 §2b — starts and drives the app) | `sonnet` |
| rule-skeptic (Phase 6 §4b, escape flow) | `sonnet` |

With the **ultracode** engine, the same assignments apply: the table above is auto-derived at HARD-GATE B2, persisted as `## Ultracode Agent Models` in `proposal.md`, and read into the Workflow args — `workflows/apply.js` hardcodes no model names.

## Execution engines (Phase 4)

Chosen per change at Phase 2's **HARD-GATE B2**, persisted as `## Engine` in `proposal.md` (resume never re-asks and never depends on session state):

| Engine | How Phase 4 runs |
|---|---|
| `native` (default) | The orchestrator dispatches each Task's implementer/reviewer one by one — current behavior. |
| `ultracode` | The Task loop runs as one deterministic Workflow script (`workflows/apply.js`): the script splits the work — one fresh implementer + verification run + reviewer agent per Task from `tasks.md` — and severity routing / FAIL counting / model escalation / incremental re-review are code paths. Structured (schema) outputs replace the `Done:`/`PASS`/`FAIL` string contracts; journal-based resume within a session. User gates (Blocked, 3-FAIL cap) surface as workflow pauses routed back to the orchestrator. **Phase 5, round 1**: at Deep depth, or at Standard depth above a size threshold (≥ 4 Tasks or ≥ 800 diff lines, `openspec/` excluded), the final review upgrades to a multi-lens panel (`workflows/final-review.js`): 3 lenses + the holistic reviewer in parallel → 2 skeptics vote on every Critical/Important candidate (downgraded items go to Notes with their original severity, or to Pre-existing) → the VERDICT is computed by the script, a compose-only judge writes the prose (per-role models: derived at HARD-GATE B2, persisted in `proposal.md`'s `## Ultracode Agent Models`). Otherwise Phase 5 stays single-reviewer. Read-only — a dead panel run is simply re-run. |

Ways to enable ultracode: the `--ultra` flag, answering the gate, or asking for it during brainstorming (flips the gate's default). Resume reads `## Engine` from `proposal.md`. Ground rules: git + `tasks.md` remain the only truth source (the workflow journal is cache); the Phase-4 sweep and every history rewrite stay orchestrator-side; Phases 1–3 and 6 are unchanged; Phase 5 uses the multi-lens panel only in round 1 at Deep depth or Standard above the size threshold (otherwise single-reviewer, as with `native`). Details: `flows/ultracode-apply.md`, `flows/ultracode-review.md`.

## Design principles

- **Project-agnostic**: works on any project that has `openspec/` initialized; project-specific review rules (e.g. Android lifecycle checks) live in the project's `REVIEW.md`, not in the prompts
- **No copying of upstream skills**: depends on `superpowers:*` via the Skill tool, so they keep getting upstream updates
- **Strong context isolation**: each subagent dispatch uses the Agent tool with a dedicated prompt template; reviewers see git diffs, never implementer narrative; per-task fresh subagent — see `SKILL.md` `## Context Isolation Rules`
- **Spec-driven, not just design-doc-driven**: Phase 2 writes openspec requirement deltas (`specs/<capability>/spec.md` with scenarios) that serve as acceptance criteria for the final-reviewer and are merged into the living spec by `openspec archive`
- **Reviews converge** (`SKILL.md` `## Review convergence rules`): verification commands run before any reviewer; re-reviews check closure and look only at the new diff; only blocking issues go back to the implementer; fixes cover the whole bug class; round 3+ dispatches no reviewer and hands the open list to the user (HARD-GATE C); a revision that changes code backfills `design.md` / specs in the same commit; pre-existing problems go to the backlog instead of blocking
- **Depth follows risk, not size**: `REVIEW.md` `sensitive_paths` make a change Deep (independent skeptic verification of every blocking finding), docs-only changes are Quick; a change that edits the review rules is always Deep
- **A change cannot modify its own checks**: reviewers read `REVIEW.md` / `CLAUDE.md` from `RULES_BASE` (the commit before the planning commit) via `git show`, never from the working tree
- **Verification means running it**: besides build and tests, final review starts the app and drives the spec scenarios (the Run gate), and records what nobody exercised
- **Fix a class at the strongest layer**: a recurring mistake is made impossible (structure, type, lint whose error names the fix, test) before it becomes a `REVIEW.md` text check; a new check counts only after it fails on a real past mistake (`Red proof:`)
- **Lessons travel**: platform-level lessons are recorded in `lessons/` and offered to every new project on the same platform
- **Checks trigger on the diff**: `REVIEW.md` checks carry a `when:` trigger, so only the 3–10 that match a change are applied; new checks must survive a skeptic and start in `## Observe` (non-blocking) before they can block
- **Approval is bound to a commit**: `review.md` records the reviewed HEAD; archive refuses silently-changed history
- **Measured**: every `review.md` carries `## Review stats` and finding dispositions; escaped bugs become eval cases (`flows/escape.md`, `evals/README.md`)
- **Conservative defaults**: no auto-merge, no auto-push, no PR; `archive` only on explicit user instruction after `APPROVED`
- **Honest abort**: `discard` deletes openspec artifacts but reports (not reverts) any code commits accumulated during the change

## Quick reference: the six phases

| Phase | What happens | Who writes |
|---|---|---|
| 1. Brainstorm | Pure dialogue via `superpowers:brainstorming`. No files written. | (none) |
| 2. Propose | HARD-GATE: TDD (Sonnet) / TDD (Opus) / Simple? Engine? Release level (major 大改動 / minor 新功能 / patch 修正 / none — asked every change)? Then `openspec new change`, write `proposal.md` (incl. `## Review Depth`, `## Release`) + `design.md` (incl. `## Verification` commands) + `specs/<capability>/spec.md` deltas. | orchestrator |
| 3. Plan | Invoke `superpowers:writing-plans`, write `tasks.md` with TDD or Simple sub-steps. One `openspec(<name>): planning` commit covers all planning artifacts. | orchestrator |
| 4. Apply | Loop per Task: implementer → per-task verification command (machine gate) → task-reviewer (spec compliance + quality, severity-tagged, bug class; round ≥ 2 reviews only the interdiff). Each is a fresh subagent. TDD Tasks leave red-phase evidence as a separate `test(...)` commit. Review rounds are recorded in `tasks.md`. | implementer subagent |
| 5. Final Review | Full verification command first, then Run (start the app, drive the spec scenarios). Depth (Quick / Standard / Deep) from the touched paths. Round 1: one Opus reviewer (or the ultracode panel) reviews the whole change, walks the spec-delta scenarios, runs `/code-review` and `/security-review` (report-only); Deep adds skeptic verification. Round 2: closure check + revision commits only. Round 3+: HARD-GATE C — no automatic reviewer, the user adjudicates the open list. Writes `review.md` with reviewed HEAD and review stats. | final-reviewer subagent |
| 6. Archive | Only on explicit user instruction after `APPROVED`, and only if HEAD is still the reviewed HEAD. Pre-existing items go to `openspec/backlog.md`; `openspec archive` merges spec deltas into `openspec/specs/`; the project version is bumped and a bilingual release note prepended (`flows/release.md`; deferred to merge when parallel branches would race); Haiku subagent commits (message includes `Testing:` / `Risk:`). Offers to add recurring finding classes to `REVIEW.md`. STOP — no merge / push / PR (say "ship" afterwards for the optional PR hand-off, `flows/ship.md`). | archive-committer subagent |

## Recovery paths

| Situation | Handling |
|---|---|
| implementer returns `Blocked: <reason>` | pause, surface the reason, ask the user how to proceed |
| task-reviewer FAILs 2× consecutively on same Task | 3rd implementer dispatch escalates to `opus` |
| verification command fails after a Task | counts as a FAIL; implementer re-dispatched with the output tail, no reviewer dispatched |
| task-reviewer FAILs 3× on same Task | pause, surface latest report; options: revisit design / rewrite Task / skip / intervene |
| task-reviewer output malformed | re-dispatch reviewer once with a note; still malformed → pause and surface |
| full verification fails at Phase 5 | `CHANGES REQUESTED` without dispatching a reviewer |
| Run fails at Phase 5 | `CHANGES REQUESTED` without dispatching a reviewer (`{class: run-failure}`) |
| Run cannot start (no device / emulator) | not the change's fault: recorded as `could not run`, user told which scenarios nobody exercised |
| implementer hits a flaky test | returns `Blocked: flaky test …`; user chooses delete-with-reason / intervene / skip — never skip, sleep, retry or loosen |
| final-reviewer = `CHANGES REQUESTED` (round < 3) | rename `review.md` → `review-r<N>.md`, append `### Revision N - Task M:` to tasks.md, loop back to Phase 4; next round is incremental |
| final review reaches round 3 with issues still open | HARD-GATE C: no reviewer is dispatched; the user picks accept-with-reasons (recorded in `review.md`, archivable) / one more diff round / revisit design / intervene |
| not `APPROVED` after an extra round-3+ review | stop and ask: revisit design / accept remaining issues with reasons / intervene |
| final-reviewer = `NEEDS DESIGN UPDATE` | rename review files to `review-superseded-d<K>-r<N>.md` (round counter resets — next review is a full round 1), append `## Revisions` to design.md, update spec deltas, regenerate tasks.md, loop back to Phase 4 |
| HEAD moved after `APPROVED` | Phase 6 asks: review the new commits / archive with an `Unreviewed:` line / stop |
| a change edits a rule file (`REVIEW.md`, `CLAUDE.md`, `.claude/**`, `.github/**`, `CODEOWNERS`, git hooks) | reviewed at Deep depth whatever `proposal.md` says; a loosened rule, verify step, CI job or hook without a stated reason is `[Important] {class: review-rules-weakened}` |
| archived change needs a PR | `flows/ship.md` on request: checks, HARD-GATE D, push + `gh pr create` from the archive message, then `/steward`; afterwards it lists the watch's commits as unreviewed |
| a bug shipped that review missed | `flows/escape.md` records it as an eval case and offers REVIEW.md fixes |
| User aborts | choose pause (keep everything) or discard (delete openspec artifacts; code commits left for user to revert manually) |

See `SKILL.md` for full details.

## Verification upgrade (2026-11)

依據 claude.dev〈How the Claude Code team thinks about verification〉（Addy Osmani，2026-11-16）做的改版。目標：驗證層不能被受審的變更修改、要實際把程式跑起來、只在 diff 命中時套用檢查、並用真實漏網 bug 衡量審查品質。下表依優先序列出**已改**項目，最後列出**刻意未改**的項目。

### 已改

| 優先 | 項目 | 改了什麼 | 檔案 |
|---|---|---|---|
| P0 | 規則來自 baseline（變更不能改到審查它的規則） | 所有 reviewer 與 lens 改用 `git show <RULES_BASE>:REVIEW.md` / `CLAUDE.md` 讀規則，`RULES_BASE` = planning commit 的 parent；Phase 5 用同一份快照判斷審查深度；變更有動到 `REVIEW.md`、`openspec/REVIEW.md`、`CLAUDE.md` 時一律 Deep（連 proposal.md 明寫的 Quick／Standard 也會被覆寫），且削弱規則本身是 `[Important] {class: review-rules-weakened}`；`review.md` 新增 `Review rules` 欄；兩支 workflow script 新增 `rulesBase` 參數與 `{RULES_BASE}` placeholder 契約檢查 | `SKILL.md`（Isolation Rule 7）、`prompts/_isolation-preamble.md`、`prompts/task-reviewer.md`、`prompts/final-reviewer.md`、`prompts/final-lens-*.md`、`phases/04-apply.md`、`phases/05-final-review.md`、`workflows/apply.js`、`workflows/final-review.js`、`flows/ultracode-apply.md`、`flows/ultracode-review.md`、`templates/review.md`、`evals/README.md` |
| P1-1 | Run 驗證：實際啟動 app、走 spec 情境 | `design.md` 的 `## Verification` 新增第三行 **Run**（指令或 `skill:<name>`，單元測試不算）；Phase 2 優先採用專案的 verify skill；Phase 5 新增 §2b Run gate：Full 通過後由 sonnet 子代理啟動 app、逐一走 spec-delta 情境、輸出逐步 PASS／FAIL 與證據（存在 `.git/super-spec/<name>/run-evidence/`，不會被 commit）。FAIL → 不派 reviewer、直接 `CHANGES REQUESTED {class: run-failure}`；環境無法啟動（沒有模擬器）→ 記為 `could not run`、不算變更的錯，但要告訴使用者哪些情境沒人跑過。Run 結果併入 `{VERIFICATION}` 給 reviewer 與 spec lens 當證據；沒被 Run 涵蓋的情境標「checked by reading only」。`review.md` 新增 `Run` 欄，archive commit 的 `Testing:` 一併記錄 Run 結果（含 `none`） | `templates/design.md`、`phases/02-propose.md`、`phases/05-final-review.md`、`phases/06-archive.md`、`prompts/final-reviewer.md`、`prompts/final-lens-spec.md`、`workflows/final-review.js`、`templates/review.md`、`SKILL.md`（收斂規則 8） |
| P1-2 | Android verify skill 範本 | 新增 `examples/verify-skill.android/SKILL.md`：adb 確認裝置 → `installDebug` → `am start -W` → 用 uiautomator dump 找元件、`input tap/text` 操作 → screencap 截圖 → `logcat -b crash`／`FATAL EXCEPTION`／`ANR` 健康檢查，附 MediaCodec／RTSP 選用檢查與固定回報格式；pre-flight 新增第 6 節，新變更時若專案沒有 verify skill 會提議從範本建立 | `examples/verify-skill.android/SKILL.md`、`flows/pre-flight.md`、`SKILL.md`（Template index） |
| P2-1 | diff 觸發的檢查清單 | `REVIEW.md` 的 `## Always check` 改為 `- [id] when: <glob／關鍵字> → check: <要看什麼> (source: <案例或 PR>)`；reviewer 只套用 `when:` 命中的條目（沒寫 `when:` 的照舊每次套用，舊格式相容）；Phase 5 記錄 `Checks triggered` 到 `## Review stats`；Android 範例改成 A1–A9 九條帶 trigger 的格式 | `prompts/_isolation-preamble.md`、`templates/REVIEW-rules.md`、`examples/REVIEW.android.md`、`phases/05-final-review.md`、`templates/review.md` |
| P2-2 | 不穩定測試的規定 | implementer 不得 skip／ignore、加 sleep 或拉長 timeout、重跑到通過、放寬斷言；找不到根因就回 `Blocked: flaky test …`。task-reviewer 與 final-reviewer 把這類改動標為 `[Important] {class: flaky-workaround}`。Phase 4 遇到 flaky Blocked 時只給三個選項：寫明原因後刪除測試／手動處理／略過 Task | `prompts/implementer.md`、`prompts/task-reviewer.md`、`prompts/final-reviewer.md`、`phases/04-apply.md`、`SKILL.md`（收斂規則 9） |
| P2-3 | 指定測試類型：property／differential | Phase 3 新增 override 7：重寫、移植、序列化／編解碼、狀態機、遷移、重試／正規化類的 Task 要寫 `Test strategy: property (...)` 或 `differential (...)`；Simple 模式也會寫這些測試；implementer 依語言使用 Kotest／jqwik、Hypothesis、fast-check、proptest；reviewer 找不到對應測試時標 `[Important] {class: missing-test-strategy}` | `phases/03-plan.md`、`prompts/implementer.md`、`prompts/task-reviewer.md`、`prompts/final-reviewer.md` |
| P3-2 | 新規則先觀察再生效 | `REVIEW.md` 新增 `## Observe` 區塊：命中只記 `[Minor] observe:<id>`、永不阻擋、不占 5 條 Minor 上限；Phase 6 與 escape flow 新增的規則一律先放這裡；Phase 6 會列出在 2 份以上 review 有命中的 Observe 規則，問使用者要不要升級到 `## Always check` | `prompts/_isolation-preamble.md`、`templates/REVIEW-rules.md`、`examples/REVIEW.android.md`、`phases/06-archive.md`、`flows/escape.md`、`workflows/apply.js`、`SKILL.md`（收斂規則 10） |
| P3-3 | 新規則要先經過反駁 | 新增 `prompts/rule-skeptic.md`：從「能否從 diff 判斷、trigger 對不對、是否真的重複發生、是否已被覆蓋、是否具體」五點試著推翻提議的規則，可回傳更好的 trigger；Phase 6 §4b 與 escape flow 寫入規則前都要先過這關 | `prompts/rule-skeptic.md`、`phases/06-archive.md`、`flows/escape.md` |
| P3-4 | 分階段量測 recall | `workflows/final-review.js` 回傳 `preVoteCandidates`；native-verify 與 ultracode-review 把投票前的每個候選寫進 `review.md` 新增的 `## Skeptic ledger`；`evals/README.md` 改為分別記錄「投票前抓到」與「投票後還在」，並加入過度擬合的停止條件與保留測試集的做法 | `workflows/final-review.js`、`flows/native-verify.md`、`flows/ultracode-review.md`、`templates/review.md`、`evals/README.md` |

### 刻意未改

| 優先 | 項目 | 為什麼還不改 | 什麼時候做 |
|---|---|---|---|
| P3-1 | 規則定期清理（找出從沒觸發、從沒抓到真 bug 的檢查，提議刪除） | 判斷依據是 archive 後的 `review.md` 裡的 `Checks triggered`、`Observe hits` 與 `## Skeptic ledger`。這些欄位這次才開始記錄，現在沒有任何資料，做了也無法判斷 | 累積約 10 份 archive 後的 `review.md`。預定做法：Phase 6 新增 §4c，彙整最近 10 份紀錄，列出從沒觸發、或觸發過但從未產生 Critical／Important 的條目，詢問後再刪除，不自動刪。判斷時套用下方「P3-1 的判斷框架」的四格比對表 |

#### P3-1 的判斷框架（2026-11 補記，尚未實作）

來源是 claude.dev〈The work after you open a PR〉裡 observe 模式的回顧方法：把「規則怎麼判」和「人實際怎麼做」放在一起比，先修漏判，再談放寬。對應到 super-spec：

| 規則怎麼判 | 實際結果 | 處理 |
|---|---|---|
| Quick／Standard 就通過 | 沒有 escape、使用者沒有補充意見 | 保留 |
| Quick／Standard 就通過 | 之後記錄了 escape，或使用者在 archive 前自己抓到問題 | 先處理這一格：把路徑加進 `sensitive_paths`，或走 `flows/enforcement-ladder.md` 補檢查 |
| Deep，或某條 `Always check` 命中 | 每次都沒有產生 Critical／Important | 樣本夠了再考慮縮小 `sensitive_paths` 的 glob，或把該條檢查降回 `## Observe`／刪除 |
| Deep，或某條 `Always check` 命中 | 抓到實質問題 | 保留 |

順序固定：第二格（漏判）全部處理完，才看第三格（過嚴）。實作時機不變，仍是累積約 10 份 archive 後的 `review.md`。

### 這次也沒有採用的做法

- **commit gate 的 off／observe／enforce 三段模式**：super-spec 不裝 commit hook，archive 前本來就必須通過 final review 且 HEAD 要和審查時一致，等於已經是 enforce；新規則的「先觀察」改用 `## Observe` 實作。
- **加更多 reviewer**：文章指出調好主 reviewer 通常比堆 reviewer 有效；super-spec 只在 Deep 或大型變更才啟用多視角審查，維持不變。
- **用 Stop hook 或 `/goal` 強制跑測試**：orchestrator 本來就在派 reviewer 前自己跑驗證指令，不需要另外加 hook。


## Trust upgrade (2026-11, from pstack)

參考 Lauren Tan（@poteto）的 pstack（cursor/plugins，2026-11-21 版）與她的「信任金字塔」：codebase → 靜態分析 → 驗證 → 文字規則 → 人工審查，越前面越便宜也越可靠。super-spec 原本把力氣集中在文字規則與 LLM reviewer，這次補上「把重複錯誤往上推成機器檢查」與「驗證入口要能持續維護」兩條路，並新增跨平台的經驗紀錄。

| 優先 | 項目 | 改了什麼 | 檔案 |
|---|---|---|---|
| P0-1 | 糾正往最強那層放 | 新增 `flows/enforcement-ladder.md`，Phase 6 §4b 與 escape flow 都改走它：依序判斷架構、型別、錯誤訊息寫明改法的 lint、測試，四層都不行才寫 `REVIEW.md`。1–4 層變成 `openspec/backlog.md` 的 `[Enforce]` 項目（必附 `prove_red_on`），並視需要加一條 interim 的 Observe 檢查。`REVIEW.md` 規則加上 `· enforced_by:`，新增 `## Enforced elsewhere` 規則表（reviewer 不再套用）。已有文字規則卻又再犯的類別，下一次必須升級 | `flows/enforcement-ladder.md`、`phases/06-archive.md`、`flows/escape.md`、`templates/REVIEW-rules.md`、`examples/REVIEW.android.md`、`prompts/_isolation-preamble.md`、`SKILL.md`（收斂規則 11） |
| P0-2 | 新檢查要在真實舊錯誤上跑出紅燈 | `design.md` `## Verification` 新增選填的 `Red proof: <commit> · <command>`（或 `fixture:<path>`）。Phase 5 新增 §2c，在 scratch worktree 的舊 commit 上執行新檢查，必須以該檢查本身的報錯失敗。跑出 exit 0 是 `[Critical] {class: check-never-fails}`，跑不起來則由 final reviewer 標 `[Important] {class: check-unproven}` | `templates/design.md`、`phases/02-propose.md`、`phases/05-final-review.md`、`prompts/final-reviewer.md`、`evals/README.md` |
| P1-1 | verify skill 範本補強 | 加上 Doctor（唯讀健康檢查，開跑前與任何意外後都要跑）、ready marker（畫面可操作才算啟動）、只走真實使用者路徑、檢查副作用、Isolation（不共用裝置）、Teardown。Run gate 會先跑 Doctor，Doctor 失敗算 `ERROR` 不算 `FAIL` | `examples/verify-skill.android/SKILL.md`、`phases/05-final-review.md` §2b |
| P1-2 | 功能地圖定期維護 | 新增 `/super-spec maintain-verify`：每個功能一個唯讀 subagent 讀原始碼找漂移，再實際操作每個功能，結果只有 clean／changed／blocked，只改 verify skill 本身。Phase 5 遇到 `NOT COVERED` 會提示 | `flows/maintain-verify.md`、`SKILL.md`、`phases/05-final-review.md` §7 |
| P1-3 | blocking finding 的證據等級（只記錄） | skeptic 回報 `evidence_level` 1–4（口說、指出行號、推演失敗路徑、實際執行），寫進 `## Skeptic ledger` 與 `## Review stats`。**投票規則不變**，先累積資料，等有 escape 案例再判斷低證據的 finding 是否多為誤報 | `prompts/final-skeptic.md`、`workflows/final-review.js`、`flows/native-verify.md`、`flows/ultracode-review.md`、`templates/review.md` |
| P3 | 形式驗證掛勾 | `design.md` 新增選填 `Formal:`。專案有 `.claude/skills/formal-*` 且涵蓋到本次修改的檔案時，Phase 5 §2c 會執行，失敗即 `[Critical] {class: formal-property-violated}` | `templates/design.md`、`phases/02-propose.md`、`phases/05-final-review.md` |
| 新增 | 跨平台經驗紀錄 | 見下一節 | `lessons/`、`flows/lessons.md`、`flows/pre-flight.md` §7 |

P2（roadmap #06 propose critic、#09 brainstorm 擴散）沒有實作，只在兩份 roadmap 檔補上 pstack 的對照分析，決議欄維持「尚未討論」。

**Evals 注意：** 這次動到 `prompts/final-reviewer.md`（新增 Check integrity）、`prompts/final-skeptic.md`（新增證據等級）與 `prompts/_isolation-preamble.md`（`## Enforced elsewhere`）。依 `evals/README.md`，這類修改應該先用專案裡的 escape 案例重新評分。目前還沒有任何專案累積案例，所以這次沒有跑。修改刻意不改投票規則與 severity 判定，第一個專案累積到案例後，請補跑一次並記錄結果。

### Platform lessons（跨平台經驗紀錄）

目標是同一類平台問題只付一次代價。專案自己的規則（`REVIEW.md`、lint、測試）留在專案裡，屬於平台本身的部分（任何 Android／Unity／AOSP 專案都可能踩到的）記到 super-spec 的 `lessons/`，跟著 super-spec 一起下載到每台機器、每個新專案。

| 指令 | 做什麼 |
|---|---|
| `/super-spec lessons record` | 把一個類別寫成平台 lesson：先判斷是不是平台層級、和既有條目去重（重複就累加專案數）、移除專案名稱與內部路徑、**逐條給你確認後才寫入**，寫進 skill 目錄並 commit，上傳一律走 `lessons push`。Phase 6 §4b 與 escape flow 走完 enforcement ladder 後會主動詢問 |
| `/super-spec lessons import` | 偵測專案平台（`git ls-files` 對 `detect` globs），列出還沒匯入的 lesson。選中的依 enforce 等級安裝成 `[Enforce]` backlog 項目、`REVIEW.md` 檢查（預設 Observe，`active` 的可選 Always）、`sensitive_paths`、verify skill 的 Doctor／health 步驟，並寫入 `openspec/lessons.lock` |
| `/super-spec lessons harvest` | 已經用了一陣子的專案，一次掃出 escape 案例、review 的 `{class: …}`、`## Enforced elsewhere` 等候選，批次走 record |
| `/super-spec lessons push` | 把本機的 lesson 上傳到 super-spec 的 GitHub repo。一律在暫存目錄 clone 最新的遠端，再把本機條目合併進去：新的就加上、別台機器已經記過同一類的就合併、編號撞號的自動改成下一個空號，最後掃一次隱私（application id、主機名稱、絕對路徑、金鑰）。列出計畫、你選 **Upload** 才 push，而且只動 `lessons/`。本機不是 git clone 也能用（第一次會問 repo 網址），上傳後可以選擇把本機 clone 同步成遠端版本 |

新專案第一次跑 `/super-spec` 時，pre-flight §7 會在有新 lesson 時問一次要不要匯入（可選「這個專案不要」，之後只提示新增或更新的條目）。條目格式、狀態（observe／active／retired）與隱私規則見 `lessons/README.md`。目前各平台檔都是空的，第一批會從你之後的專案 harvest 進來。

## Review convergence upgrade (2026-11, from ultra-spec)

參考 ultra-spec（leepeter121/ultra-spec，super-spec 的 fork）實測數據後移植的三項改動。目標：審查輪次靠設計收斂，而不是靠運氣；panel 門檻量的是程式碼，不是計畫長度。

| 項目 | 改了什麼 | 檔案 |
|---|---|---|
| Panel 門檻排除 `openspec/` | Standard 深度的 diff 行數改用 `git diff --shortstat <baseline>..HEAD -- . ':(exclude)openspec/'`。原本把 `tasks.md`／`design.md` 也算進去，計畫寫得越詳細就越必定觸發 panel（ultra-spec 實測：光 `tasks.md` 1308 行就把 diff 灌到 2180 行） | `flows/ultracode-review.md`、`README.md` |
| Round 3+ 不再自動審查（HARD-GATE C） | Round 1 全審、round 2 diff 模式（原本就是單 reviewer 的 closure + focus）；round ≥ 3 且上一輪是 `CHANGES REQUESTED` 時，只跑 Full／Run 機器關卡，**不派 reviewer**，直接把未關閉清單交給使用者：接受並結束（逐條寫理由，記入 `## Accepted open issues`，可 archive）／再跑一輪 diff review／回頭修設計／手動介入。上一輪是 `APPROVED`（Phase 6 送回來審新 commit）時不觸發。設計修訂（`flows/recover.md`）會把 review 檔改名成 `review-superseded-d<K>-r<N>.md` 移出計數，下一輪重新從 round 1 全審——否則從 gate C 進 recover 後，回來會直接又撞上 gate C | `phases/05-final-review.md`（§4、新增 §4b、§7）、`flows/recover.md`、`flows/resume-detection.md`、`flows/todo-tracking.md`、`SKILL.md`（收斂規則 5、flow index） |
| Revision 動到程式碼就同一個 commit 回填 design／spec | Phase 5 新增「Revision task rules」：`**Files:**` 有 `openspec/**` 以外路徑的 revision task，最後一個 sub-step 必須回填 `design.md` 與受影響的 spec，且這些文件要列進 `**Files:**`；implementer 新增 *Design-truth backfill* 節（只修事實描述；要改設計決策就回 `Blocked`）；task-reviewer 新增 design-truth sync 檢查，未同步為 `[Important] {class: design-drift}`。依據：ultra-spec 第三輪留下的 `[Important]` 有 3/4 是上一輪 revision 造成的文件與程式碼不一致 | `phases/05-final-review.md`、`flows/recover.md`、`prompts/implementer.md`、`prompts/task-reviewer.md` |

### 沒有移植的（候選改動，記在 `roadmap/`）

> ⚠ **以下任何一項要實作前，都必須先與 repo 擁有者（JC）討論、確認後才動手。** `roadmap/` 只是候選清單與當時的分析，不是已核准的計畫；執行 `/super-spec` 時也不讀它。

每項的 ultra-spec 做法、來源檔、移植要改的檔、取捨、當時建議，以及**討論時要決定的事**，都在 `roadmap/` 各自的檔案裡；規則見 `roadmap/README.md`。

| # | 項目 | 當時建議 | 為什麼還沒做 |
|---|---|---|---|
| 1 | Final-review 改成 core lens + adversarial + over-engineering 三 lens | 推薦優先討論 | 會改動 panel 結構與 skeptic 票數，且要確保 Android lifecycle 檢查不被稀釋 |
| 2 | Commit 定位改用路徑／trailer（不靠 subject `--grep`） | 推薦 | 純可攜性修正，但要決定 trailer 名稱與舊變更相容 |
| 3 | Archive 縮成 2–4 個邏輯 commit | 看偏好 | 唯一會改寫歷史的流程，需確認你要 1 個還是多個 commit |
| 4 | `tasks.md` lint 腳本 | 可考慮 | 多一個 Python 依賴，門檻需依專案校準 |
| 5 | Panel 門檻刪除「Task 數 ≥ 4」 | 等資料 | 需要累積 review stats 才能判斷 |
| 6 | Propose 階段 critic 審四份文件 | 可考慮 | 每個變更多一次 dispatch |
| 7 | Plan-review gate + waves 平行 apply | 暫不建議 | 複雜度高，Android／AOSP 平行 build 收益存疑 |
| 8 | Cost-fit 模型分配 + 每次啟動前確認 | 暫不建議 | 犧牲可預測性，互動變多 |
| 9 | Brainstorm 多 agent 擴散 | 暫不建議 | 每個變更都付成本，需要 Workflow 工具 |
| 10 | 只保留 ultracode、移除 native | 不建議 | 失去沒有 Workflow 工具時的退路 |


## Ship upgrade (2026-11)

依據 claude.dev〈The work after you open a PR〉（2026-11）做的改版。那篇文章談的是 PR 開出去之後的工作（CI 失敗、審查意見、與主線衝突），以及用 `/code-review`、`/ship`、`/steward` 把這些交給 agent。super-spec 原本停在 archive，這次補上「archive 之後」的選用銜接，並修掉一個規則檔保護的缺口。預設行為沒有變：不 merge、不 push、不開 PR。

### 已改

| 優先 | 項目 | 改了什麼 | 檔案 |
|---|---|---|---|
| P0 | 規則檔保護範圍擴大 | 原本只有 `REVIEW.md`、`openspec/REVIEW.md`、`CLAUDE.md` 算規則檔。但 Run gate 執行的是工作目錄裡的 verify skill，一個變更可以改掉驗證自己的步驟而不被升到 Deep。現在 `RULES_TOUCHED` 的範圍是：`REVIEW.md`、任何 `CLAUDE.md`、任何 `.claude/` 底下的檔案（verify skill、steward 規則、`settings.json`、hooks）、`.github/**`、`CODEOWNERS`、`.husky/`、`.githooks/`。命中一律 Deep（`proposal.md` 明寫 Quick／Standard 也會被覆寫），reviewer 把沒有說明理由的放寬標為 `[Important] {class: review-rules-weakened}`，包含刪掉 verify 步驟或健康檢查、CI job 改成可失敗、放寬 `settings.json` 權限、讓 steward 能做更多事。為了本次變更的情境新增 verify 步驟或 feature map 條目不算放寬。`review.md` 的 `Review rules` 欄改為列出被動到的路徑 | `phases/05-final-review.md`（§1、§3）、`prompts/_isolation-preamble.md`、`prompts/final-reviewer.md`、`prompts/task-reviewer.md`、`templates/review.md`、`SKILL.md`（Isolation Rule 7） |
| P1-1 | archive 之後的選用銜接流程 | 新增 `flows/ship.md`，只在使用者 archive 後明講「ship」或執行 `/super-spec ship [<name>]` 時進入。步驟：檢查前置條件 → 確認 steward 規則 → HARD-GATE D（列出分支、要推的 commit、PR 標題與內文、所有警告、監看的風險說明，使用者確認後才動作）→ haiku 子代理 `git push` 與 `gh pr create`（標題與內文取自 archive commit）→ `/steward <pr>` 開始監看。再次進入時會先列出監看期間推上去的 commit，並標明這些沒有經過 super-spec 審查。`ship` 成為保留字，不能當變更名稱 | `flows/ship.md`、`SKILL.md`（Invocation、Flow index）、`phases/06-archive.md`（§5） |
| P1-2 | steward 規則範本 | 新增 `examples/steward-skill.android/SKILL.md`：只做小修；要求不同行為、改公開 API、擴大範圍、動到 `openspec/specs/**` 描述的行為時停下來留言；同一個 check 推 3 次還失敗就回報試過什麼；不得編輯規則檔、簽章設定、版本號；不得弱化測試或關掉 lint；列名的 flaky CI job 可以重跑一次；Manifest、AIDL、ProGuard 衝突要逐項合併 | `examples/steward-skill.android/SKILL.md`、`SKILL.md`（Template index） |
| P2 | `REVIEW.md` 要讓其他讀者也看得懂 | 範本與 Android 範例最上方新增明文的 `## How to read this file`：Important 的定義、`when:` 命中才套用、`## Observe` 命中最多算 Nit、`## Enforced elsewhere` 不回報、改規則檔時要檢查有沒有放寬。原本這些語意只寫在 super-spec 的 prompt 和 HTML 註解裡，雲端的 Code Review、PR Steward 或同事讀同一份檔案時看不到。範本的 `sensitive_paths` 不再預設列 `.github/workflows/**`（規則檔已經一律 Deep） | `templates/REVIEW-rules.md`、`examples/REVIEW.android.md` |

已經在用 super-spec 的專案：把範本裡的 `## How to read this file` 整段貼到自己的 `REVIEW.md` 最上方即可，其餘不用動。

### 為什麼用 `/steward`，不直接用 `/ship`

| `/ship` 的行為 | 在 super-spec 之後會發生什麼 | `flows/ship.md` 的做法 |
|---|---|---|
| commit 待處理變更，效果等同 `git add -A` | pre-flight 允許未追蹤檔案存在，暫存檔會被一起 commit | 不用 `/ship` commit，直接推 archive commit；未追蹤檔案只列出、不處理 |
| 開 PR 後跑一次 `/code-review` | final review 已經在 `Reviewed HEAD` 跑過，重複花費 | 自己開 PR，再用只監看、不審查的 `/steward` |
| 監看會推修正 commit | 變更已 archive，這些 commit 沒人審，`design.md` 與 spec 也無法回填 | 用 steward 規則限制只能小修；再次進入流程時列出這些 commit |

### 文章提到、流程裡已寫明的限制

- 監看以你的身分在你的機器上執行，會把 base branch 合併進來並執行專案指令；能合併進 base branch 的人都能讓程式在你的機器上跑。只用在信任所有合併者的 repo。HARD-GATE D 會原文顯示這段。
- session 關掉或機器休眠就停。Windows 上不會啟動監看，bypass-permissions 模式也不會。
- repo 的 `.claude/settings.json` 若有針對 Bash 的 `PreToolUse`／`PermissionRequest` hook，監看無法執行。super-spec 的 supervisor 裝在 `.claude/settings.local.json` 且有一個 Bash matcher，**會不會擋住監看還沒實測**；流程把它列為警告，並寫了擋住時的處理方式。
- 監看的 commit 與 push 不會跑 repo 的 git hooks，必要的檢查要放在 CI 與 branch rules。

### 刻意未改

| 項目 | 為什麼不改 |
|---|---|
| pre-flight 不詢問 steward 規則 | pre-flight 每個新變更都會跑。很多 repo（包含 super-spec 自己）直接推主線、從不開 PR，每次都問一遍沒有意義。改在 `flows/ship.md` §2 第一次要開 PR 時才問 |
| Windows 上監看不啟動，不寫進 `lessons/` | `lessons/README.md` 規定每條 lesson 都要來自實際發生過的事。這一條目前只是文章的說法，所以寫在 `flows/ship.md` 的前置檢查；實際遇到後再用 `/super-spec lessons record` 記錄 |
| `.claude/approvals.yml`、PR Steward（雲端）、自訂分類器 | 需要組織管理員與預算，政策用到 Claude 審查時連 observe 模式也會計費。屬於團隊層級設定，不是這個 skill 的工作 |
| override（Claude 審查通過就降低人工門檻）、auto-merge | 與「archive 與 merge 都要人明講」的設計相反。`flows/ship.md` 明文禁止 merge 與開啟 auto-merge |
| observe 模式的四格比對表 | 併入已延後的 P3-1，見「Verification upgrade」一節的「P3-1 的判斷框架」。現在沒有資料可比，只記錄做法 |

## Context checkpoints (2026-12)

Phase 1–3 是和使用者的對話，這些對話會在長時間、無人看管的 Phase 4 開始前就把 orchestrator 的 context 塞滿。原本只能自己判斷何時 `/clear`，清錯時間點會丟掉只存在對話裡的狀態。

`openspec/changes/<name>/` 加上 git 本來就是完整的 handoff，`/super-spec <name>` 的 resume detection 就是 pickup。這次補上的是一個安全的停點，到了會主動問你：

| 檢查點 | 接續位置 |
|---|---|
| Phase 3 的 planning commit 之後（唯一一個） | Phase 4 |

到檢查點時先確認追蹤中的檔案沒有未提交的修改（否則 pre-flight §3 會擋住接續），然後用 AskUserQuestion 問：**先清空**（停下來，你執行 `/clear` 後再 `/super-spec <name>`，從 Phase 4 接續）或**直接繼續**（在目前的 context 進 Phase 4）。這時你一定在場（剛通過 Phase 1–3 的關卡），所以主動問比要你記得指令直覺。`/clear` 只能由使用者下，skill 不會也無法替你執行。不想被問就加 `--no-checkpoint`，或在對話裡說這次不要停；兩者都只對當次有效。

Phase 4 與 Phase 5 不停：這兩段本來就是要全力跑完的部分，而且工作都已經在全新的 subagent（或 Workflow）裡執行。`flows/context-checkpoint.md` 也列出**不能** clear 的時間點：native Task 做到一半、ultracode Workflow 執行中或暫停中、Phase 1 HARD-GATE A 之前、Phase 2 的 `proposal.md` 寫好之前、Phase 5 進行中。

**和 `handoff.md` 並用時（2026-12-03）**：repo 根目錄有 `handoff.md` 時，檢查點的「先清空」輸出會多一行，提醒這份交接檔比檢查點舊、不知道這個 change，請用 `/super-spec <name>` 接續，而不是 `/pickup`（或先用 `/handoff` 重寫）。Phase 6 封存結束時也會提醒：`handoff.md` 還把這個 change 當成進行中，離開前要先 `/handoff`。兩處都只提醒，super-spec 不會寫入或修改 `handoff.md`。起因是 `/pickup` 只比對 `HEAD` 與 `git status`，而 openspec 的工作資料夾不進 git，看不出交接檔已經過期。

### 刻意未改

| 項目 | 為什麼不改 |
|---|---|
| 把整個 super-spec 包進 subagent 執行 | HARD-GATE A／B／B2／C、失敗上限、abort 都要用 AskUserQuestion 問使用者，subagent 不能問；而且 super-spec 在 Phase 4／5 自己就會派 subagent，subagent 裡不能再派 subagent，會破壞 Context Isolation Rules |
| Phase 4 → 5、以及 native 每幾個 Task 的檢查點 | 會擋住夜間無人看管的執行：停在那裡等回覆，Phase 5 整晚不會開始。Phase 4／5 的工作都在 subagent 裡，主 context 增長有限 |
| Phase 5 結束後的檢查點 | Phase 5 之後只剩 archive，而 archive 本來就要使用者明講才執行，使用者自己可以在那裡 `/clear` |

## Release versioning (2026-12)

每跑完一次 super-spec（Phase 6 封存時）壓**專案**的版本號，並在 release note 最上方加一筆新紀錄。流程在 `flows/release.md`，由 Phase 6 新增的 §2b 呼叫。

以下是與 repo 擁有者討論後的決定，要改之前先討論：

| 項目 | 決定 |
|---|---|
| 壓誰的版本 | 用 super-spec 開發的專案本身，不是 super-spec |
| 版本規則從哪來 | 第一次封存時先讀專案歷史：版本 tag、版本欄位（Gradle `versionName`／`versionCode`、Unity `bundleVersion`、`pubspec.yaml`、`package.json`、`pyproject.toml`、`Cargo.toml`、Xcode、`VERSION` 等），再用 `git log -S` 看過去怎麼壓的。**有版本就照專案的規則壓**；完全沒有，就從啟用 super-spec 開始壓（第一次發版時新建 `VERSION`，第一版 `1.0.0`）。結果確認後寫進 `openspec/release.md`，之後每次直接讀，不再重新偵測（可以手改） |
| 升哪一級 | **每次開 super-spec 都要跟使用者討論**：Phase 2 新增 HARD-GATE B3，問這次是 major（大改動，例 2.0.0）、minor（新功能，例 1.1.0）、patch（修正，例 1.0.1）或不發版，寫進 `proposal.md` 的 `## Release`。封存時照這個等級壓版，只再確認一次；實際交付和當初決定的等級對不上時（例如決定 patch 卻新增了需求）會先提醒 |
| release note | 中英文各一段、同樣的條目，每段最多 4 條，一句話寫給使用者看。新的加在最上方，**舊紀錄一律不改不刪**，用 `git diff --numstat` 檢查刪除行數必須是 0 |
| tag | 暫時不建 |
| 平行分支 | 在功能分支封存時，如果 base 分支在分支建立後已經壓過版，或其他分支還有未封存的 change，就**改在 merge 後壓**：封存時只把 release note 草稿存成 `release-note.md`（`status: pending`），merge 進 base 後執行 `/super-spec release` 依序壓版本號；pre-flight 在 base 分支看到待處理的項目會提醒一行 |
| commit | 預設跟封存一起進同一個 archive commit（訊息多一行 `Release:`）；專案歷史若是另開 release commit，就照專案的格式另開 |

連帶修改：`prompts/archive-committer.md` 允許 commit `{RELEASE_PATHS}` 列出的版本檔與 release note（其他 `openspec/` 以外的路徑仍然拒絕）；`release` 不能當 change 名稱。
