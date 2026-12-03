# Ship — hand an archived change to a pull request (optional, on request only)

**Trigger:** after an archive, the user says "ship" / "open a PR" / "steward the PR", or runs `/super-spec ship [<name>]`. Runs outside any change (skip the entry-phase steps).

**Never automatic.** Phase 6 still ends with no merge, no push and no PR. This flow is the only place super-spec pushes or opens a PR, and it does so only after the user confirms at step 3. It never merges, never turns on auto-merge and never force-pushes.

**Why a flow of its own:** after a PR is open, the remaining work is small and interrupting — a failed check, a conflict with the base branch, a review comment. Claude Code's `/steward` can watch a PR and handle those. Used straight after `/super-spec`, the generic commands collide with what the workflow already guarantees:

| Generic behavior | Why it collides here | What this flow does instead |
|---|---|---|
| `/ship` commits pending work the way `git add -A` would | pre-flight allows untracked files, so scratch files would be committed | never uses `/ship` to commit; pushes the archive commit as it is |
| `/ship` runs `/code-review` on the new PR | the final review already ran it on `Reviewed HEAD` | opens the PR itself, then uses `/steward` (watch only, no second review) |
| the watch pushes fix commits | the change is archived: nobody in super-spec reviews those commits, and `design.md` / the spec deltas are no longer open for backfill | keeps the watch to small fixes through steward rules (step 2), and reports its commits afterwards (step 6) |

## 1. Preconditions

Run these in order. A **halt** stops the flow with the reason; a **warn** is shown at the step-3 gate.

1. **Find the archive commit.** `git log --grep='^Archive: openspec/changes/' --format='%H %s' -n 1` (with `<name>` given: `--grep='^Archive: openspec/changes/<name>$'`). None → halt: `Nothing archived on this branch. Finish /super-spec <name> first.`
2. **Commits after it.** `git log --oneline <archive_hash>..HEAD`. Subjects starting with `docs(review): enforce recurring classes` are Phase 6 §4b's own commit, and a release commit made by `flows/release.md` §3d (the project's release subject pattern from `openspec/release.md`) is Phase 6's too — both fine. Anything else → warn: `<k> commit(s) after the archive were never reviewed: <short hashes>`.
3. **Tracked files clean.** `git status --porcelain --untracked-files=no` non-empty → halt (same message as pre-flight §3). Untracked files → warn with the list: they stay local; this flow does not stage them.
4. **Branch.** `BRANCH=$(git branch --show-current)`; `BASE=$(git symbolic-ref --short refs/remotes/origin/HEAD | sed 's@^origin/@@')` (fails → ask the user for the base branch). If `BRANCH` = `BASE`, a PR cannot be opened from it → ask (AskUserQuestion):
   - **Create a branch here** → `git switch -c <name>` (the change name; if it exists, `<name>-pr`). Say plainly that the local `BASE` still holds these commits and this flow will not rewind it.
   - **Stop**.
5. **GitHub CLI.** `gh auth status` fails → halt: `Run gh auth login first.`
6. **Existing PR.** `gh pr view --json number,state,url 2>/dev/null`. An open PR → step 3 offers only "Steward this PR" / "Stop". A merged or closed PR → halt and say so.
7. **Things that stop the watch from starting** — check and collect as warns (the PR can still be opened):
   - Windows: the watch does not start there.
   - bypass-permissions mode: no watch.
   - the repo's `.claude/settings.json` has a `PreToolUse` or `PermissionRequest` hook that matches Bash: the watch cannot run.
   - the super-spec supervisor is installed (`.claude/settings.local.json` has its hooks, one of them matching Bash): **not verified** whether this blocks the watch. If `/steward` refuses to start and names hooks, take the supervisor's Bash entry out for this session or run the watch from a second checkout.
   - outside auto mode, the watch stops at every permission prompt until someone answers.

## 2. Steward rules

The watch reads `.claude/skills/steward/SKILL.md` from the working directory — not this file — so the limits on what it may fix have to live there.

`ls .claude/skills/steward/SKILL.md 2>/dev/null`. Missing → ask once (AskUserQuestion):
> "This repo has no steward rules, so a PR watch would fix checks, conflicts and comments with its defaults. Create rules now?"
- **Create from the Android example** → copy this skill's `examples/steward-skill.android/` to `.claude/skills/steward/`, tell the user to fill in its PROJECT block, wait for "done", then delegate a haiku Agent subagent to commit just that folder: `chore(steward): add steward rules` (opening line and failure rules as in `phases/06-archive.md` step 4). Tell the user this commit will be in the PR, and that it is a rule file: reviewers should read it the way they read a CI change.
- **Not now** → continue; add the warn `no steward rules — the watch uses its defaults`.

Steward rules narrow what the watch does. They cannot widen its built-in limits, and anyone who can merge into the repo can edit them — which is why `.claude/**` counts as a rule file in `phases/05-final-review.md` §1.

## 3. HARD-GATE D — confirm before anything leaves this machine

Show:

- branch → base, and `git log --oneline origin/<BASE>..HEAD`
- PR title = the archive commit's subject; PR body = the rest of its message
- every warn collected in steps 1–2
- what a watch means, in these words: `The watch runs on this machine as you, with your GitHub login and your usage. It merges <BASE> into the branch and runs the project's commands, so anyone who can merge into <BASE> can get code to run here. It stops when the session closes or the machine sleeps. Use it only where you trust everyone who can merge.`

Ask (AskUserQuestion):

- **Open the PR and steward it** → steps 4 and 5.
- **Open the PR only** → step 4, then stop.
- **Stop** → nothing is pushed.

## 4. Push and open the PR

Delegate to a **haiku** Agent subagent (opening line `你是被主 session 委派的子代理，可以直接用 Bash 執行 git 與 gh 命令，不需要再往下委派。`; on any failure report stderr verbatim and stop — no force-push, no `--no-verify`, no retry with different flags):

1. `git push -u origin <BRANCH>`
2. Write the PR body to a temp file outside the repo (`mktemp`): the archive commit body verbatim (`git log -1 --format=%b <archive_hash>`), plus — when step 1.2 warned — one line `Unreviewed after archive: <short hashes>`.
3. `gh pr create --base <BASE> --head <BRANCH> --title "<archive subject>" --body-file <tmp>`; delete the temp file.
4. Report the PR number and URL.

A rejected push (branch protection, non-fast-forward) is reported as is. Do not work around it.

## 5. Start the watch

Invoke `/steward <pr number>` (Skill tool). It only watches: failing checks, conflicts with the base branch, review comments. It does not review first and does not commit pending work.

- `/steward` is not available (older Claude Code) → say so; the PR is open; stop.
- The watch refuses to start → relay its reason word for word; the PR is open; stop.
- The PR carries the `Steward` label → the team's cloud PR Steward owns it and the local watch will not run; say so and stop.

Then tell the user:

```
PR #<n> is open: <url>
Watching it from this session. Keep the session open and the machine awake.
Stop with /steward stop. One watch per session — starting another ends this one.
To start the next change now, use a second checkout or worktree: the watch needs this branch checked out.
```

## 6. Report what the watch did (`/super-spec ship <name>` again, or "ship status")

Entered again while the PR is open (step 1.6 found it), report first, before the step-3 gate:

```
git fetch origin <BRANCH>
git log --format='%h %an %s' <archive_hash>..origin/<BRANCH>
git diff --name-only <archive_hash>..origin/<BRANCH>
```

- No commits besides Phase 6 §4b's `docs(review): …` → `No commits since the archive.`
- Otherwise list them; mark merges of `<BASE>` as merges and the rest as steward fixes.
- **Nobody in super-spec reviewed these.** Say that in one line, every time.
- Flag in a separate line any commit touching `openspec/specs/**`, `openspec/changes/archive/**`, or a rule file (the list in `phases/05-final-review.md` §1). Steward rules tell the watch to leave those alone; a commit that touches one needs a human look before merge.
- A review comment that asks for different behavior, a new API or a wider scope is not steward work. If the PR has one open, say: `This needs its own change: /super-spec <short description>` — never reopen the archived change.

Then offer step 3's "Steward this PR" / "Stop" as usual.

## Rules

- No merge, no auto-merge, no force-push, no approval on the user's behalf — in this flow or in anything it starts.
- The watch's commits and pushes do not run the repo's git hooks. A check that must hold belongs in CI and branch rules, not in a local hook.
- AI review and an AI watch miss things. Existing tests, scanners and human reviewers stay.
- Whoever starts the watch owns what it pushes, the same as if they had typed it.
