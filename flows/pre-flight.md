# Pre-flight

Run on every `/super-spec` invocation. Halt on first failure.

## 1. openspec CLI present

Run: `openspec --version`

If non-zero exit, halt with:
```
openspec CLI not installed. Install:
  npm i -g @openspec/cli
See https://openspec.dev for details.
```

## 2. openspec/ initialized in current project

Run: `openspec list`

If it errors (exit non-zero), ask the user (use AskUserQuestion):
> "openspec is not initialized in this project. Initialize now?"
Options: `yes` / `no`.
- `yes` → run `openspec init`, continue
- `no` → halt

## 3. No tracked-file changes (untracked files are allowed)

Run: `git status --porcelain --untracked-files=no`

If non-empty, halt with:
```
Tracked files have uncommitted changes. Please commit, stash, or discard them before /super-spec.
(Untracked files are OK and do not block.)

<output of `git status --short --untracked-files=no`>
```

## 4. `--ultra` flag → Workflow tool availability (conditional)

Only when the invocation included `--ultra`: check whether the **Workflow** tool is available in the current toolset. If it is not, announce:

```
Workflow tool unavailable in this session — the ultracode engine cannot run.
HARD-GATE B2 will default to native (you can still pick ultracode for a later session; the choice persists in proposal.md).
```

and continue (do **not** halt). This is a soft check — the authoritative fallback happens again at Phase 4 entry (`flows/ultracode-apply.md` step 1).

## 5. Project review rules (soft; new changes only)

Reviewers read `REVIEW.md` (repo root or `openspec/REVIEW.md`) for project-specific failure modes, sensitive paths, and paths to skip. Without it they fall back to generic rules and depth `auto` can never resolve to Deep.

Only when this invocation starts a **new** change (not a resume), check `ls REVIEW.md openspec/REVIEW.md 2>/dev/null`. If neither exists, ask once (AskUserQuestion):
> "This repo has no REVIEW.md, so reviewers only apply generic rules and no path is treated as sensitive. Create one now?"
- **Create from the generic template** → copy `templates/REVIEW-rules.md` (this skill's directory) to `REVIEW.md`
- **Create from the Android example** → copy `examples/REVIEW.android.md` to `REVIEW.md`
- **Not now** → continue

After creating, show the file path and tell the user to trim and fill it in; then delegate a haiku Agent subagent to commit just that file: `docs(review): add REVIEW.md` (this lands before the planning commit, so it is not part of the change). Never halt on this check.

## 6. Verify skill (soft; new changes only)

Final review's Run gate (`phases/05-final-review.md` §2b) starts the app and drives the spec scenarios. It works best with a project verify skill that knows how to boot and drive this app.

Only when this invocation starts a **new** change, check `ls .claude/skills/verify*/SKILL.md */.claude/skills/verify*/SKILL.md 2>/dev/null`. If nothing is found, ask once (AskUserQuestion):
> "This repo has no verify skill, so the final review can only start the app if design.md names a command. Create one now?"
- **Create from the Android example** → copy this skill's `examples/verify-skill.android/` to `.claude/skills/verify/`; tell the user to fill in its PROJECT block (package, launch activity, feature map)
- **Not now** → continue

After creating, delegate a haiku Agent subagent to commit just that folder: `chore(verify): add verify skill` (lands before the planning commit, so it is not part of the change). Never halt on this check.

## 7. Platform lessons (soft; new changes only)

Only when this invocation starts a **new** change: run `flows/lessons.md` §1 (detect platforms) and §3 step 2 (find candidates) silently — read the matching `lessons/*.md` in this skill's directory and `openspec/lessons.lock`. If there are no candidates, say nothing. Otherwise ask once (AskUserQuestion):
> "super-spec has <k> lessons from other <platforms> projects that this repo has not imported (<a> active, <o> observe). Review them now?"
- **Review now** → Read `flows/lessons.md` and continue from §3 step 3 (its commit lands before the planning commit).
- **Not now** → continue; ask again next time.
- **Not for this project** → write every candidate to `openspec/lessons.lock` as `declined …` (commit it with the same haiku subagent rules, `chore(lessons): decline platform lessons`), so only new or updated lessons are offered later.

Never halt on this check.

## 8. Knowledge graph (soft)

Optional, and only when `graphify-out/graph.json` exists at the repo root — a graphify knowledge graph of this codebase. No such file → skip silently; never offer to build one.

1. **The graph stays out of git.** `git ls-files -- graphify-out | head -1` prints a path → the graph is tracked. graphify's git hooks rewrite it after every commit, so a tracked graph leaves the tree dirty and step 3 would refuse the next run. Say so in one line, do not refresh it (step 2), and use it as it is. Never stage or commit anything under `graphify-out/`.
2. **Freshness.** Compare the graph's recorded commit with HEAD:
   ```
   python -c "import json;print(json.load(open('graphify-out/graph.json',encoding='utf-8')).get('built_at_commit',''))"
   git rev-parse HEAD
   ```
   Different → run `graphify update .` from the repo root (code part only, no LLM, no cost). A run that reports no change is normal: a commit that only touched documents does not rewrite the graph, so the recorded commit stays at the last commit that changed code. The command is missing or fails → announce `Knowledge graph could not be refreshed (built at <short hash>) — treat what it says as possibly out of date.` and continue.
3. Announce `Knowledge graph: graphify-out/ (built at <short hash>)` and keep `GRAPH` = available for Phase 1.

How it is used — the same rules in every phase:

- **Ask the graph before sweeping the code.** For a question about architecture or call relationships, Read `graphify-out/GRAPH_REPORT.md`, or use `graphify query "<question>"`, `graphify explain "<node>"`, `graphify path "<A>" "<B>"`, before any broad search.
- **The graph is an index, not the source.** It can be older than the code. Open the actual source file before changing code, writing `design.md`, or stating a conclusion.
- **Documents are not refreshed by `graphify update`.** If a `.md` the question depends on changed since the graph was built, read the file itself.
- **What the graph leaves out is read directly.** Follow the project's `CLAUDE.md` for the files its graph does not cover.
- **Orchestrator and Phase-1 exploration only.** Nothing from the graph goes into an implementer or reviewer prompt (`SKILL.md` Context Isolation Rule 5); reviewers judge the diff and the files on disk.

Never halt on this check.

## 9. codegraph (soft; new changes only)

codegraph is an optional local code index for Claude Code (MCP server `codegraph`). super-spec ships an installer for it: `scripts/setup-codegraph.sh` (macOS / Linux / Git Bash) and `scripts/setup-codegraph.ps1` (Windows PowerShell), pinned to a reviewed version. A git clone cannot run anything by itself, so this check is where a new machine gets offered the install.

Only when this invocation starts a **new** change:

1. `codegraph --version` succeeds → skip silently.
2. `~/.super-spec/codegraph-declined` exists → skip silently.
3. Otherwise ask once (AskUserQuestion):
   > "codegraph (local code index for Claude Code) is not installed on this machine. super-spec includes a pinned installer. Install it now?"
   - **Install now** → tell the user in one block what it will do: `npm i -g @colbymchenry/codegraph@<pinned>`, turn its telemetry off, then wire it into Claude Code globally (edits `~/.claude.json`, `~/.claude/settings.json`, `~/.claude/CLAUDE.md`; auto-allows `mcp__codegraph__*` and turns on its UserPromptSubmit prompt hook — `codegraph uninstall` reverses all of it). Then run, from this skill's directory, `bash scripts/setup-codegraph.sh --yes` (Windows: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup-codegraph.ps1 -Yes`). Do **not** pass `--init`: the project index is the user's call. Report the script's last lines; on a non-zero exit, show its message and continue. Tell the user to restart Claude Code for the MCP server to load.
   - **Not now** → continue; ask again next time.
   - **Never on this machine** → create the empty file `~/.super-spec/codegraph-declined` and continue.

Never halt on this check, and never install without the user choosing **Install now** in this session. On a company computer, say once that its security policy decides whether such a tool may be installed.

## 10. Pending releases (soft)

If the current branch is the base branch (`git symbolic-ref --short refs/remotes/origin/HEAD`, without `origin/`) and `git grep -l '^status: pending' -- 'openspec/changes/archive/*/release-note.md'` finds anything, say in one line: `<k> merged change(s) still wait for a version bump — run /super-spec release.` Do not run it; continue.

## Branch policy

Do **NOT** check the current branch. Do **NOT** create a new branch. All commits go on the current branch.
