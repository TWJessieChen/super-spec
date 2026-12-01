---
platform: windows-python
detect: [**/*.py]
---

# Lessons — Windows desktop apps in Python (Tk, OpenCV, native tools)

<!-- Entries use the format in lessons/README.md. Ids: L-WINPY-001, L-WINPY-002, … (never reused).
     Written by `/super-spec lessons record` / `harvest`; read by `/super-spec lessons import`. -->

### L-WINPY-001 · cv2-imread-nonascii-path
- status: observe
- updated: 2026-11-24
- when: **/*.py with `cv2.imread`, `cv2.imwrite`, `cv2.VideoWriter`
- symptom: On Windows, reading or writing an image under a path with non-ASCII characters (e.g. CJK folder names) silently returns None / writes nothing.
- root_cause: OpenCV's file I/O uses the ANSI code page for paths and cannot open Unicode paths.
- enforce: lint — ban direct cv2.imread/imwrite via a ruff/flake8 rule whose message names the wrapper (np.fromfile + cv2.imdecode, cv2.imencode + tofile).
- review_check: image paths that can contain user-chosen or localized folder names go through a Unicode-safe wrapper, not cv2.imread/imwrite directly.
- sensitive_paths: none
- verify: run the image pipeline once from a folder with a non-ASCII name.
- evidence: 1 project(s) · first seen 2026-11 · build issue · proved_red: no

### L-WINPY-002 · git-bash-rewrites-device-paths
- status: observe
- updated: 2026-11-24
- when: scripts or commands calling `adb shell`/`adb push` with absolute POSIX paths from Git Bash
- symptom: A device path such as /data/... arrives at the device as a Windows-style path under the Git install directory, and the command fails or touches the wrong location.
- root_cause: MSYS path conversion in Git Bash rewrites arguments that look like POSIX absolute paths before they reach the native executable.
- enforce: review — set MSYS_NO_PATHCONV=1 (or double the leading slash) for such commands; needs judgment per call site.
- review_check: adb/native commands run from Git Bash with absolute device paths set MSYS_NO_PATHCONV=1.
- sensitive_paths: none
- verify: none
- evidence: 1 project(s) · first seen 2026-11 · build issue · proved_red: no

### L-WINPY-003 · tk-event-generate-on-withdrawn-root
- status: observe
- updated: 2026-11-24
- when: tests/**/*.py with `event_generate` on a Tk root created for tests
- symptom: Tk tests that simulate events with event_generate never see the handler run.
- root_cause: Tk does not dispatch generated events for windows that are withdrawn / not mapped.
- enforce: test — call the bound handler directly in unit tests; use event_generate only on a mapped window.
- review_check: GUI unit tests drive handlers directly instead of relying on event_generate on a withdrawn root.
- sensitive_paths: none
- verify: none
- evidence: 1 project(s) · first seen 2026-11 · build issue · proved_red: no

### L-WINPY-004 · stale-import-path-after-install
- status: observe
- updated: 2026-11-28
- when: **/*.py with `pip install`, `subprocess` + `-m pip`, `find_spec`, `importlib.invalidate_caches`
- symptom: An app that installs its missing packages with pip at start-up reports the install as failed (imports still fail) although pip succeeded; a restart works.
- root_cause: For a per-machine Python and a non-admin user, pip installs into the user site-packages; when that folder did not exist at interpreter start, `site` never put it on sys.path, and invalidate_caches() does not add it.
- enforce: test — after a successful in-process install, add `site.getusersitepackages()` to sys.path (site.addsitedir) before re-checking; unit-test the re-check with a freshly created user site dir.
- review_check: after installing packages in-process, the user site-packages created during the run is added to sys.path before imports are re-checked.
- sensitive_paths: none
- verify: run the first-start install once as a non-admin user with no user site-packages folder.
- evidence: 1 project(s) · first seen 2026-11 · recurring class ×3 · proved_red: no

### L-WINPY-005 · cmd-c-quote-stripping
- status: observe
- updated: 2026-11-28
- when: **/*.py with `subprocess` and `"cmd"`, `/c`, `.bat`, `.cmd`
- symptom: Running a .bat through `cmd /c` fails with "is not recognized as an internal or external command" whenever the script path contains a space (e.g. an install folder with a space).
- root_cause: Without /s, cmd /c removes the first and last quote of the whole command line when the line starts with a quote, so a quoted script path followed by quoted arguments loses its quoting.
- enforce: test — build the line with subprocess.list2cmdline and run `cmd /s /c "<line>"`; test by really running a stub .bat placed in a folder whose name contains a space.
- review_check: .bat/.cmd files launched through cmd /c survive a script path and arguments containing spaces (use /s plus one extra pair of quotes around the whole line).
- sensitive_paths: none
- verify: run the feature once from an install folder whose path contains a space.
- evidence: 1 project(s) · first seen 2026-11 · recurring class ×2 · proved_red: no

### L-WINPY-006 · powershell-single-element-array-unrolled
- status: observe
- updated: 2026-11-28
- when: **/*.ps1, **/*.bat with embedded PowerShell, keywords `ConvertFrom-Json`, `-is [array]`, `-is [System.Array]`, `return`
- symptom: A list read from JSON works with 0 or 2+ items but is treated as "not a list" (or loses items) when it has exactly one item.
- root_cause: PowerShell unrolls arrays written to the pipeline; a function returning a one-element array returns the single element, so `-is [array]` and `.Count` checks fail.
- enforce: test — wrap results in @(...) at the call site (or return with the unary comma `, $list`); test every list-reading path with exactly one element.
- review_check: PowerShell code that returns or receives a list wraps it with @(...) or returns it with `,`, and the one-element case is tested.
- sensitive_paths: none
- verify: none
- evidence: 1 project(s) · first seen 2026-11 · escape (pre-existing bug found in review) · proved_red: no

### L-WINPY-007 · tk-dialog-parent-destroyed
- status: observe
- updated: 2026-11-28
- when: **/*.py with `messagebox.`, `Toplevel`, `parent=`, `after(` refresh loops
- symptom: An error or confirmation dialog in a Tk app disappears by itself, or is never seen, when it was opened from a secondary window.
- root_cause: Tk destroys a dialog together with its parent; a periodic refresh (after() loop) that closes the secondary window while the modal dialog's nested event loop is running takes the dialog with it.
- enforce: structure — open every dialog through one helper that parents it to the main window (or another window no refresh closes); direct messagebox/Toplevel calls elsewhere are not allowed.
- review_check: dialogs are parented to a window that no timer or refresh can destroy while the dialog is open.
- sensitive_paths: none
- verify: none
- evidence: 1 project(s) · first seen 2026-11 · recurring class ×3 · proved_red: no

### L-WINPY-008 · mkstemp-hangs-on-refused-folder
- status: active
- updated: 2026-11-29
- when: **/*.py with `tempfile.mkstemp`, `NamedTemporaryFile`, `TemporaryFile` used with `dir=` (a folder other than the system temp folder)
- symptom: The program shows no window / never returns from a save when its data folder does not allow new files (access-control refusal, e.g. installed under a protected folder); no error, the process looks hung at full CPU.
- root_cause: On Windows `tempfile._mkstemp_inner` treats a PermissionError in an existing folder as a name collision and tries the next random name, up to TMP_MAX (2147483647) times; `os.access(dir, W_OK)` only looks at the read-only attribute, so an ACL refusal is not recognised.
- enforce: test — create temp files beside the destination with one helper: `os.open(O_CREAT|O_EXCL)`, retry only on FileExistsError (bounded), raise every other OSError at once; a source check forbids `tempfile.mkstemp(dir=...)` elsewhere; test on a folder made to refuse writes with `icacls <dir> /deny <user>:(OI)(CI)(WD,AD)`, each call bounded by a worker-thread timeout.
- review_check: temp files created in an application or data folder do not use tempfile.mkstemp / NamedTemporaryFile with dir=; a refused folder makes the write fail at once, and a test proves it on a folder that really refuses writes.
- sensitive_paths: none
- verify: start the app once with its data folder set to refuse new files (icacls deny WD,AD); it must show its "cannot save" message and open, not hang.
- evidence: 1 project(s) · first seen 2026-11 · run failure (app hung at start-up) · proved_red: yes

### L-WINPY-009 · tk-object-freed-in-other-thread
- status: observe
- updated: 2026-11-29
- when: **/*.py with `tk.Tk(`, `Toplevel`, `.destroy()`, `threading.Thread`, `gc.collect`
- symptom: A packaged (PyInstaller) Tk app ends by itself shortly after a window or dialog was closed, exit code 0x80000003, with `Tcl_AsyncDelete: async handler deleted by the wrong thread` when a console is attached. From source and in unit tests it rarely shows.
- root_cause: A closed window's Python objects (root, widgets, variables, images) stay alive in reference cycles, including the frames of a caught exception's traceback. The cyclic garbage collector later runs in whichever thread allocates next — often a worker thread — and frees the Tcl objects there; Tcl aborts the process.
- enforce: test — a window helper drops every reference to its root and widgets when it closes (also on the error path, after clearing the traceback frames) and runs `gc.collect()` in the Tk thread before returning; a test asserts via weakref that no Tk object of the window survives the call, including when building it raises.
- review_check: every short-lived Tk window releases its root, widgets, variables and images in the Tk thread before control returns to code that runs worker threads; no Tk object is kept in a closure, an exception or a module global after the window closed.
- sensitive_paths: none
- verify: with the packaged exe, close each dialog shown before or beside the main window and keep the app running for a minute with its worker threads active; it must stay alive and exit with 0.
- evidence: 1 project(s) · first seen 2026-11 · build issue (exe aborted after a start-up notice) · proved_red: no

### L-WINPY-010 · json-unencodable-string-blocks-save
- status: observe
- updated: 2026-11-29
- when: **/*.py with `json.loads` / `json.load` of a user-editable file together with `json.dumps(..., ensure_ascii=False)` or `write_text(..., encoding="utf-8")`
- symptom: After a hand edit of a JSON settings file, every later save by the program fails ("not saved" at each start), although the file loads and the program otherwise works.
- root_cause: `json.loads` accepts an escaped lone surrogate such as "\ud800" as a str (in keys as well as values); writing it back with ensure_ascii=False and UTF-8 raises UnicodeEncodeError, so a writer that keeps the keys it does not own can never write the file again.
- enforce: test — serialise through one helper that writes any character UTF-8 cannot encode as its \uXXXX escape and leaves the rest unescaped; treat such a key or value as unusable content when reading (never pass it to the GUI); test a lone surrogate at every position of a rich document: read, check, and each writer succeed and leave no temp file.
- review_check: text read from a user-editable JSON file can always be written back: strings UTF-8 cannot encode are escaped on write and are not shown or used as they are.
- sensitive_paths: none
- verify: none
- evidence: 1 project(s) · first seen 2026-11 · recurring class ×2 (found in review) · proved_red: no

### L-WINPY-011 · reparse-point-treated-as-link
- status: observe
- updated: 2026-12-02
- when: **/*.py with `st_file_attributes`, `FILE_ATTRIBUTE_REPARSE_POINT`, `0x400`, `islink`, `isjunction`
- symptom: In a folder synced by a cloud client with on-demand files (or on a deduplicated volume), a tool that deletes or skips "links" deletes or ignores ordinary user files.
- root_cause: FILE_ATTRIBUTE_REPARSE_POINT is set on every reparse point, not only on symbolic links and junctions; cloud placeholders and deduplicated files carry it too. `os.path.isjunction` exists only from Python 3.12, which tempts code into testing the bare attribute.
- enforce: test — one helper decides "is a link": `os.path.islink`, or the reparse attribute together with `st_reparse_tag == stat.IO_REPARSE_TAG_MOUNT_POINT` (or `os.path.isjunction` on 3.12+); a unit test gives it a stat result with the attribute set and another tag and expects False.
- review_check: code that treats a file as a link on Windows checks the reparse tag (symbolic link or mount point), not the reparse-point attribute alone.
- sensitive_paths: none
- verify: run the clean-up or delete feature once on a folder inside a cloud-synced directory with on-demand files; no ordinary file may be removed or skipped as a link.
- evidence: 1 project(s) · first seen 2026-12 · pre-existing bug found in final review (not yet seen in the field) · proved_red: no

### L-WINPY-012 · copy-item-flattens-symlinks
- status: observe
- updated: 2026-12-02
- when: **/*.ps1 with `Copy-Item` and `-Recurse` in test, simulation or packaging scripts
- symptom: A scripted scenario "the folder holds a symbolic link" is never really exercised: in the copy of the sample folder the script works on, the link has become a plain file or folder with the target's content.
- root_cause: Windows PowerShell 5.1 `Copy-Item` follows file and directory symbolic links and writes regular copies of their targets; it has no switch to keep links.
- enforce: review — create the link in the working copy after the copy (`New-Item -ItemType SymbolicLink`, or `os.symlink` from Python) and assert it is a reparse point before the step under test; needs judgment per script.
- review_check: a script that copies a sample folder with Copy-Item does not rely on links inside the sample; a link scenario creates the link after the copy and first checks that it is a link.
- sensitive_paths: none
- verify: none
- evidence: 1 project(s) · first seen 2026-12 · build issue (a run script could not drive a link scenario; behaviour confirmed on PowerShell 5.1) · proved_red: no
