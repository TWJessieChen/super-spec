# Release — bump the project version and prepend a release note

**Called from:** `phases/06-archive.md` §2b (archive time, every archived change), and `/super-spec release` (merge time, for changes whose bump was deferred). Runs on the **project's** version, not super-spec's.

**Owner decisions (2026-12, do not change without discussing with the repo owner):**

1. The project's own versioning wins. Read its history first; if it has a version, follow its rules. If it has none, versioning starts with the first change archived under super-spec.
2. The release config is derived from that detection (§1–§2) and stored in `openspec/release.md`.
3. Release notes are bilingual (Traditional Chinese + English), short and plain. New entries go on top; **old entries are never edited or removed**.
4. No git tags.
5. When parallel branches would race for the same version number, the bump moves from archive time to merge time (§3a, §6).

Never push. Never rewrite earlier release notes. Never change a version source the config does not list.

---

## 1. Release config

Read `openspec/release.md`.

- **Exists** → use it. Do not re-detect. (The user may have edited it; it wins over anything you would detect.)
- **Missing** → run §2 once, show the result, confirm with the user, write the file. It is committed together with the archive (it lives under `openspec/`).

Format (keep the keys; free text is allowed in `project_rules`):

```
# Release config (super-spec)

Written by super-spec `flows/release.md` §2 on <YYYY-MM-DD>. Edit freely — super-spec reads this file on every archive and never re-detects while it exists.

scheme: project            # project = follow the rules below, taken from the project's history; semver = super-spec default
started_by_super_spec: false   # true when the project had no version before super-spec
version_sources:
  - file: app/build.gradle.kts
    field: versionName
    rule: semver — level from the spec deltas, confirmed at archive
  - file: app/build.gradle.kts
    field: versionCode
    rule: +1 on every release
notes_file: RELEASE_NOTES.md
notes_heading: "## v<version> — <YYYY-MM-DD>"
commit_rule: in-archive-commit   # or: separate-commit "<subject pattern from history, e.g. chore(release): v<version>>"
project_rules: |
  <what the history shows, in plain sentences — e.g. "bumps are separate commits `chore: bump version to X`", "versionCode increments by 1", "minor bump per feature">
evidence:
  - <short hash> <subject>     # the commits / tags the rules were read from (≤ 8)
```

## 2. Detect the project's versioning (first archive only)

Read-only. Exclude build outputs (`build/`, `node_modules/`, `.gradle/`, `Library/`, `out/`, `dist/`).

1. **Tags:** `git tag --list --sort=-v:refname | head -20` — version-like tags (`v1.2.3`, `1.2`, `release-…`).
2. **Version sources** — Grep for the field that exists in this stack:
   - Android / Gradle: `versionName`, `versionCode` in `**/build.gradle`, `**/build.gradle.kts`, `gradle.properties`, `gradle/libs.versions.toml`
   - Unity: `bundleVersion`, `AndroidBundleVersionCode`, `buildNumber` in `ProjectSettings/ProjectSettings.asset`
   - Flutter / Dart: `version:` in `pubspec.yaml` (`1.2.3+45` — the `+N` is the build number)
   - Node: `"version"` in `package.json` (root, not `node_modules`)
   - Python: `version` in `pyproject.toml` / `setup.cfg` / `__version__`
   - Rust: `version` in `Cargo.toml` `[package]`; CMake: `project(… VERSION x.y.z)`
   - Apple: `MARKETING_VERSION`, `CURRENT_PROJECT_VERSION` in `*.pbxproj` / `*.xcconfig`
   - Plain: `VERSION`, `version.txt`
3. **How the project bumps:** for each source found, `git log -S'<field>' --format='%h %ad %s' --date=short -n 15 -- <file>`. Read off: separate bump commits or bumps inside feature commits; their subject pattern; whether a build number goes up on every bump; how the version moves (semver, date-based, build-only).
4. **Existing notes:** `CHANGELOG.md`, `RELEASE_NOTES.md`, `docs/*changelog*`, `docs/*release*`. Note its heading format and order (newest first or last).
5. **Decide:**
   - Any of 1–4 found → `scheme: project`, `started_by_super_spec: false`. Fill `version_sources`, `commit_rule`, `notes_file` (the existing file, else `RELEASE_NOTES.md`), `notes_heading` (the existing format, else the default) and `project_rules` from what the history shows. Current version = the value in the sources now.
   - Nothing found → `scheme: semver`, `started_by_super_spec: true`. Version source: a stack field that exists but was never bumped (e.g. a template `versionName "1.0"`) — take its value as the starting point; otherwise the source is `VERSION` at the repo root (`file: VERSION`, `field: whole file`), not created yet — the first release creates it with `1.0.0` (§3b.1). `notes_file: RELEASE_NOTES.md`, `commit_rule: in-archive-commit`.
   - The existing notes file lists newest last → follow the project: record `notes_order: newest-last` and append at the end instead. The never-edit rule is unchanged.
6. Show the draft config with its evidence lines and ask (AskUserQuestion): **Use this** / **Adjust** (free text, then re-show) / **Do not version this project** (write `scheme: none` — every later archive skips this flow silently).

## 3. Archive time (from `phases/06-archive.md` §2b)

`scheme: none` → return `RELEASE=skipped` immediately.

### 3a. Parallel-branch check — bump now, or at merge?

```
BRANCH=$(git branch --show-current)
BASE=$(git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null | sed 's@^origin/@@')   # fails → main if it exists, else master
```

- `BRANCH` = `BASE` → **bump now** (3b).
- Otherwise, `git fetch origin "$BASE"` (failure → skip check i and say so), then the change is **parallel** when either holds:
  1. `git diff --name-only "$(git merge-base HEAD origin/$BASE)" "origin/$BASE" -- <every version_sources file> <notes_file>` is non-empty — someone released on the base branch since this branch started.
  2. Another branch (local or remote, not `BASE`, not this one, last commit within 60 days: `git for-each-ref --format='%(refname:short) %(committerdate:unix)' refs/heads refs/remotes`) has an un-archived change: `git diff --name-only "$(git merge-base HEAD <b>)" <b> -- openspec/changes/ ':(exclude)openspec/changes/archive/'` is non-empty.
- Not parallel → **bump now** (3b). Parallel → **defer** (3c). Announce which, with the branch or file that decided it.

### 3b. Bump now

1. **Level — agreed with the user at Phase 2 HARD-GATE B3**, recorded as `## Release` in the archived `proposal.md`. The owner's rule:
   - **major** = 大改動 → `x.0.0` (e.g. `1.4.2 → 2.0.0`)
   - **minor** = 新功能 → `1.x.0` (e.g. `1.0.0 → 1.1.0`)
   - **patch** = 修正 → `1.0.x` (e.g. `1.0.0 → 1.0.1`)
   - **none** → `RELEASE=skipped`, nothing written.
   `scheme: project` with a non-semver rule (date-based, build-only, …) → compute what `project_rules` says for that level.
   **First release of a project versioned by super-spec** (`started_by_super_spec: true` and `VERSION` does not exist yet) → the version is **`1.0.0`** whatever the level.
   Re-confirm (AskUserQuestion): **<level> → v<next>（Phase 2 決定）** / **another level** / **No release for this change**. If the delivery drifted from the agreed level — the spec deltas now `REMOVED` a requirement or break a `MODIFIED` one while the level is minor/patch, or `ADDED` one while it is patch — say so in one line above the question. `proposal.md` has no `## Release` (a change started before B3 existed) → ask the full B3 question here instead.
2. **Write the version** to every `version_sources` entry by its `rule` (a build number goes up by exactly 1). Then `git diff -- <those files>` must show only those fields changed; anything else → revert your edit to that file and halt.
3. **Write the note** (§4): save it to `openspec/changes/archive/<dated-dir>/release-note.md` with front matter `status: released v<version>` and `bump: <level>`, and insert it into `notes_file` (§5).
4. **Stage** the version files and `notes_file`: `git add -- <paths>`. Return `RELEASE=v<version> (<level>)` and `RELEASE_PATHS=<the paths>` to Phase 6.
   - `commit_rule: separate-commit` → do **not** stage; return `RELEASE_COMMIT=pending` so Phase 6 commits them after the squash (§3d).

### 3c. Defer to merge

Write the note (§4) to `openspec/changes/archive/<dated-dir>/release-note.md` with front matter:

```
---
status: pending
bump: <level from 3b.1, after the same re-confirmation>
change: <name>
---
```

Use `v<next>` as a placeholder version in the heading — it is replaced at merge time. Touch no version source and not `notes_file`. Return `RELEASE=deferred to merge` (no `RELEASE_PATHS`). Tell the user: after this branch is merged into `<BASE>`, run `/super-spec release` there.

### 3d. Separate release commit (only when `commit_rule: separate-commit`)

After `phases/06-archive.md` §4 has squashed, delegate to a **haiku** Agent subagent (same opening line and failure rules as Phase 6 §4): `git add` only the version files and `notes_file`, commit with the project's subject pattern from `commit_rule` (e.g. `chore(release): v1.4.0`). Report the hash.

## 4. Release note format

Short and plain, for people who use the product — not for reviewers.

```
## v1.4.0 — 2026-12-03

**中文**
- 新增：<使用者看得到的新功能，一句話>
- 修正：<修了什麼問題>
- 已知問題：<只有 review.md 有 Accepted open issues 時才寫>

**English**
- Added: <same item>
- Fixed: <same item>
- Known issues: <same item>
```

- At most 4 bullets per language; the two languages list the **same items** in the same order.
- One sentence each: Chinese ≤ 40 characters, English ≤ 80. Lead with the label (`新增／修正／變更／移除／已知問題` · `Added / Fixed / Changed / Removed / Known issues`).
- Say what changed for the user. No file paths, hashes, class names, task numbers or review jargon.
- Sources: the delivered commits read in Phase 6 §1a, the requirement names in the spec deltas, and `## Accepted open issues` in `review.md`.
- Chinese text follows Taiwan usage: Taiwan terms, full-width punctuation (`，`、`「」`), a half-width space between Chinese and Latin letters or digits.
- Heading: `notes_heading` from the config (the project's own format when it has one).

## 5. Insert into `notes_file` — never edit what is already there

- File missing → create it with:
  ```
  # Release Notes

  新版本在最上方。Newest first.

  ```
- `notes_order: newest-first` (default) → insert the new entry directly above the first existing `## ` heading (or at the end of the file when there is none), followed by one blank line. `newest-last` → append at the end.
- **Append-only check (mechanical, required):** `git diff --numstat -- <notes_file>` must show **0 deleted lines**. Any deletion → `git checkout -- <notes_file>`, redo the insert once; a second failure halts. A prompt reminder is not enough here — this check is what keeps the history intact.

## 6. Merge time — `/super-spec release`

Runs outside any change (skip the entry-phase steps). Use it after merging a branch whose archive said `deferred to merge`.

1. Must be on `BASE` with tracked files clean (`git status --porcelain --untracked-files=no` empty); otherwise halt and say why. If `origin/BASE` is ahead of local, warn — the user may want to pull first.
2. Find pending notes: `git grep -l '^status: pending' -- 'openspec/changes/archive/*/release-note.md'`. None → `No pending releases.` and stop.
3. Order them by when each landed on this branch: `git log --diff-filter=A --format=%ct -n 1 -- <file>` (oldest first).
4. Show the list (change, suggested bump, the version it would get, computed one after another from the current sources) and ask (AskUserQuestion): **Release all in this order** / **Adjust** (free text) / **Stop**.
5. For each, in order: apply 3b.2 (version), replace the placeholder heading with the real version and date, insert into `notes_file` (§5 incl. the append-only check), set the note's front matter to `status: released v<version>`.
6. Commit per `commit_rule`: `in-archive-commit` cannot apply after the fact, so use one commit per version, `chore(release): v<version> — <change name>` (or the project's pattern for `separate-commit`). Delegate each commit to a **haiku** Agent subagent that `git add`s only that version's files: the version sources, `notes_file` and that change's `release-note.md`. Never push.
7. Report: the versions created, their commits, and that nothing was pushed.
