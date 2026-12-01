---
platform: _common
detect: always
---

# Lessons — any project (platform-independent)

<!-- Entries use the format in lessons/README.md. Ids: L-COMMON-001, L-COMMON-002, … (never reused).
     Written by `/super-spec lessons record` / `harvest`; read by `/super-spec lessons import`. -->

### L-COMMON-001 · partial-copy-no-rollback
- status: observe
- updated: 2026-11-28
- when: code writing or replacing several output files as one set (`os.replace`, `copyfile`, `copy2`, `rename` in a loop)
- symptom: After an error partway (file locked by a viewer, disk full), the output folder holds a mix of new and old files, or an old file is gone with no backup.
- root_cause: Each file is replaced on its own; there is no all-or-nothing step and the backups are deleted on the error path.
- enforce: test — inject an OSError on the n-th replace and assert every file is either all-new or all-old, temps are gone, and a backup that could not be restored is kept.
- review_check: a step that replaces several files as one set restores already-replaced files from backups on any error, removes temps, and never deletes a backup it could not restore.
- sensitive_paths: none
- verify: none
- evidence: 1 project(s) · first seen 2026-11 · recurring class ×5 · proved_red: no

### L-COMMON-002 · untracked-required-asset
- status: observe
- updated: 2026-11-28
- when: .gitignore, build scripts, packaging config (`--add-data`, resource folders), tests reading resource files
- symptom: The app, its build or its tests work on the author's machine but fail on a fresh clone because a required resource file is missing.
- root_cause: A broad ignore pattern (e.g. `*.png`) excludes files the code or the build script needs, so they were never committed.
- enforce: test — a test asserts that every file the build bundles or the code loads at start-up is listed by `git ls-files`.
- review_check: every file the code reads from its resource folder, or the build checks or bundles, is tracked and not excluded by .gitignore.
- sensitive_paths: none
- verify: build and run the tests from a fresh clone.
- evidence: 1 project(s) · first seen 2026-11 · recurring class ×3 · proved_red: no

### L-COMMON-003 · atomic-write-temp-names
- status: observe
- updated: 2026-11-29
- when: code using `os.replace` / rename with a temp file, `tempfile.mkstemp`, names ending in `.tmp`
- symptom: Two writers (two instances, or a write plus a backup copy) overwrite each other's temp file; or, once temp names are random, files left by a crash pile up forever.
- root_cause: A fixed `<name>.tmp` is shared by every writer; random temp names fix that but nothing ever deletes the ones a crash left behind.
- enforce: test — use unique temp names with a recognisable prefix (created with an exclusive open that fails at once on a refused folder — not `tempfile.mkstemp(dir=...)` on Windows, see L-WINPY-008) and, at start-up, delete only files matching this program's exact temp-name shape that are older than a safe age; test that recent and foreign files are kept.
- review_check: atomic writes use a unique temp name, and leftovers of this program's own temp names are cleaned by exact pattern and age, never by a broad glob.
- sensitive_paths: none
- verify: none
- evidence: 1 project(s) · first seen 2026-11 · recurring class ×2 · proved_red: no

### L-COMMON-004 · failure-path-tested-only-with-stubs
- status: observe
- updated: 2026-11-29
- when: tests that replace a writer / opener / network call with a stub that raises or returns failure (`monkeypatch`, `mock.patch`, fakes) for a requirement of the form "when X cannot be written / read / reached, tell the user"
- symptom: Every "cannot save" test passes, but on a real folder that refuses writes (or a real locked file, a real dropped connection) the program hangs, crashes or fails with a different error, and the promised message never appears.
- root_cause: The stub replaces exactly the call whose real failure behaviour is unknown: the platform call may retry, block, or raise another exception type than the stub does, so the failure branch under test is never reached in reality.
- enforce: test — for each failure requirement keep at least one test (or one scripted run step) that produces the failure with the real mechanism (access-control refusal, a file held open, a closed port) and bounds the call with a timeout so a hang fails the test; stubs are fine for the remaining variants.
- review_check: a requirement about behaviour on failure has at least one test or run step that causes the failure for real, not only by replacing the failing call.
- sensitive_paths: none
- verify: add one run step per "cannot write / cannot read" scenario that uses a really refused folder or locked file.
- evidence: 1 project(s) · first seen 2026-11 · run failure (hang found only by a real run in final review) · proved_red: no

### L-COMMON-005 · stepwise-conflict-settling-misses-chains
- status: observe
- updated: 2026-12-01
- when: code that decides which of several user overrides / entries to keep when they can clash with each other and with defaults (keywords `clash`, `conflict`, `fallback`, `revert`, `goes back`, `priority`)
- symptom: With three or more entries that depend on each other, one entry is dropped although nothing in the final result conflicts with it, and the message names an entry that no longer holds the value.
- root_cause: The rule was written as a procedure (go through the entries in order, revert the one that clashes, repeat). A revert changes what the others clash with, so every patched procedure left another chain that breaks it.
- enforce: test — define the result first (of all conflict-free choices, the one preferred by a stated order), then compare the implementation with an independent brute-force enumeration on seeded random inputs dense enough to form chains; also assert that every dropped entry really conflicts with the result.
- review_check: a rule that keeps some of several mutually constraining entries states the result it must produce, and a test compares it with a brute-force reference on generated inputs.
- sensitive_paths: none
- verify: none
- evidence: 1 project(s) · first seen 2026-12 · recurring class ×2 (two final-review rounds) · proved_red: no

### L-COMMON-006 · own-state-file-read-through-link
- status: observe
- updated: 2026-12-02
- when: code that reads a program-owned state or record file from a user-writable folder and uses it to decide what to delete or keep (`read_bytes`, `open(`, `json.load` near `unlink`, `rmtree`, `remove`)
- symptom: When the state file is a link, the program takes its keep-or-delete decisions from a file outside its folder, although its deleting code carefully refuses to follow links.
- root_cause: Link handling was added to the code that deletes only; the reader opens the path with a call that follows links.
- enforce: test — the reader gives "no data" for a link or a non-regular file (lstat first); test with a real link to a file outside the folder: the decision is the one made without that file, and the outside file keeps its bytes.
- review_check: where a program refuses to follow links when deleting in a folder, its readers of state files in that folder also refuse links and non-regular files.
- sensitive_paths: none
- verify: none
- evidence: 1 project(s) · first seen 2026-12 · found in final review, fixed in the next change · proved_red: no
