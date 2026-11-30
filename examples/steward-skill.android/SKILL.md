---
name: steward
description: House rules for looking after pull requests in this Android repository
user-invocable: false
disable-model-invocation: true
---

# steward — how pull requests are looked after here

<!-- Example for super-spec. Copy this folder to `.claude/skills/steward/` in your repo and fill in the
     PROJECT block. It is read by a PR watch (`/steward`, `/ship`, and a team's cloud PR Steward) while it
     fixes failing checks, resolves conflicts with the base branch and answers review comments.
     `user-invocable: false` keeps it out of the `/` menu; `disable-model-invocation: true` stops Claude from
     picking it on its own.
     A local watch reads this file from the working directory; a cloud PR Steward reads the default branch.
     These rules narrow what a watch does. They cannot widen its built-in limits. Anyone who can merge into
     the repo can edit this file, so review a change to it the way you review a CI change — super-spec treats
     `.claude/**` as a rule file and reviews such a change at Deep depth.
     Keep it short: every line is read on every watch turn. -->

## PROJECT (fill in)

- Run before pushing any fix: `./gradlew testDebugUnitTest lintDebug` <!-- the Full command from your design.md files -->
- Regenerate, never hand-edit: `<e.g. gradle.lockfile → ./gradlew dependencies --write-locks; generated sources under build/ are never committed>`
- Known flaky CI jobs: `<job name — tracking issue | none>`
- Base branch: `<main>`

## Small fixes only

Fix what a check or a comment points at, and nothing else. Stop and leave a PR comment for the author instead of changing code when:

- a comment asks for different behavior, a new or changed public API, or a wider scope
- the fix would change behavior that a file under `openspec/specs/**` describes — that needs its own `/super-spec` change, where the spec and the code change together
- a security finding cannot be fixed without a design decision
- the same check still fails after 3 pushes — say what you tried each time

Comments about API design, architecture or naming of public symbols are the author's to answer.

## Never edit

- `openspec/specs/**`, `openspec/changes/archive/**`, `openspec/backlog.md`
- `REVIEW.md`, `CLAUDE.md`, anything under `.claude/` or `.github/`, `CODEOWNERS`, git hooks
- signing config (`**/signing*.gradle*`, keystores), `gradle/wrapper/**`, `versionCode` / `versionName`

## Tests and checks

- Do not make a test pass by weakening it: no `@Ignore` / `@Disabled`, no added sleep or longer timeout, no looser assertion, no retry-until-green inside the test.
- A job listed under "Known flaky CI jobs" may be re-run **once**. If it fails again, treat the failure as real. Re-running a job is allowed; editing the test to hide the flake is not.
- A job not on that list that fails and then passes on re-run: say so in a PR comment so it can be added to the list or fixed.
- Do not silence lint: no new `@SuppressLint`, `tools:ignore`, `lint-baseline.xml` entry or `abortOnError false`. Fix the code the rule points at, or leave a comment.
- Do not change `minSdk`, `targetSdk`, `compileSdk`, the Android Gradle Plugin, Kotlin or NDK version to get a check green.

## Conflicts with the base branch

- Keep both sides' intent. If you cannot tell what the base-branch side meant, stop and comment.
- `AndroidManifest.xml`, `*.aidl`, `proguard-rules.pro`, `consumer-rules.pro`: a conflict here is never resolved by picking one side whole. Merge entry by entry.
- Resource files (`strings.xml` and translations): keep every key from both sides.
- A conflict inside `openspec/**` → stop and comment; the author resolves it.
- Lockfiles and generated files: regenerate with the PROJECT command.

## Commits

- One fix per commit: `fix(<module>): <what was wrong> (<check name | comment link>)`.
- Run the PROJECT command before every push. A red local run is not pushed.
