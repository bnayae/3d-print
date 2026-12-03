# Print app and project-only install: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** the 3d-print plugin loads only in the projects folder, and a Claude app ("הדפסה") shows the print state on the phone, a second screen and Claude desktop, fed by its installed copy on the Mac.

**Architecture:** the plugin stays installed at user scope but disabled there; the toolkit writes `enabledPlugins` into the projects folder's and each project's `.claude/settings.json`. A new `3dp app snapshot` command gives a trimmed, path-free JSON of the pane state, build and printer status. One artifact page (`app/`) runs it from its installed desktop copy (`desktop` capability) and saves the result to its `db` doc `print/now`; every other copy reads that doc live.

**Tech Stack:** Python toolkit (`uv run pytest` in `toolkit/`); TSX hooks module (`claude plugin validate . && tsc -p . && claude plugin test .`); plain HTML + ES module for the page, its pure logic tested with `node --test` (Node 24); claude-artifacts MCP tools to publish.

**Spec:** `docs/superpowers/specs/2026-12-03-print-app-and-scope-design.md`

## Global Constraints

- Plugin id `3d-print@3d-print`. Off at user scope (`false` in `~/.claude/settings.json`), on in `<projects>/.claude/settings.json` and `<project>/.claude/settings.json`. Merge those files, never overwrite other keys.
- Off in this repo and in `../hello-3d-print`; test from the repo with `claude --plugin-dir .`.
- The `db` holds display fields only: no file paths under the home folder, no `AD5X_*` values, nothing from `_private/`.
- `db` rule: `{path: "print", read: "owner", write: "owner"}`. Doc `print/now`.
- The app is view-only: no button in it acts on the printer or the chat.
- Hebrew first: `<html dir="rtl" lang="he">`, right-aligned, slot 1 on the right.
- `db` values are set with `textContent`; a link only if it starts with `https://`.
- Stale after **120 s** without a bridge write; the bridge writes on change and at least every **60 s**.
- Bridge cadence: `3dp app snapshot` every **5 s**; with `--status` every **10 s** while printing, **60 s** otherwise.
- `"full-access"` asked from a click the first time; on later launches start by itself when `permissions.state("full-access")` is `"granted"`. No Mac notifications.
- The artifact's slug and URL live only in `~/.config/3d-print/app.json` (`config.home()`), never in the repo.
- After each feature commit: `scripts/update-local-install.sh`; move the task on the work status board (memory "work status board").

## Review Focus

1. **A project folder created before this change** (no `.claude/settings.json`): `3dp env --projects` must enable the plugin there, found also inside grouping folders (`harry-potter/sorting-hat`). Test in Task 1.
2. **An existing `.claude/settings.json` with the user's own keys or `enabledPlugins` entries:** they survive. Test in Task 1.
3. **No pane state, no build, or the printer unreachable:** `3dp app snapshot` still returns `ok` with nulls and `reachable: false`, and the page shows "אין פרויקט פעיל" / "המדפסת לא זמינה" rather than nothing. Tests in Tasks 3 and 4.
4. **A `viewer_url` that is not `https://`, or a printer `file` that is a full path:** dropped or cut to the base name before it reaches the `db`. Test in Task 3.
5. **The Mac app closed for hours:** the phone shows the age and the "not updating" line, never progress that looks live. Test in Task 4.

---

### Task 1: The toolkit enables the plugin per folder

**Files:**

- Modify: `toolkit/src/print3d/projectdir.py` (add `enable_plugin`, `find_projects`; call `enable_plugin` in `init_project`)
- Modify: `toolkit/src/print3d/environment.py` (`run_env(write, projects=False)`; new check "plugin enabled here")
- Modify: `toolkit/src/print3d/cli.py` (`env --projects`)
- Test: `toolkit/tests/test_projectdir.py`, `toolkit/tests/test_environment.py`

**Interfaces:**

- Produces: `PLUGIN_ID = "3d-print@3d-print"`; `enable_plugin(dir: Path) -> bool` (True when the file changed); `find_projects(root: Path) -> list[Path]` (every folder under `root` holding a `PROJECT.md`, sorted, skipping `_private` and dot folders); `3dp env --projects` adds `"projects": [str, ...]` (refreshed folders) to the outputs and re-runs `upsert_block(<project>/CLAUDE.md, PROJECT_CLAUDE_MD)` and `enable_plugin` for each.

- [ ] **Step 1: Write the failing tests**

```python
def test_enable_plugin_creates_settings(tmp_path):
    assert enable_plugin(tmp_path) is True
    data = json.loads((tmp_path / ".claude/settings.json").read_text())
    assert data == {"enabledPlugins": {"3d-print@3d-print": True}}
    assert enable_plugin(tmp_path) is False  # already there: no write

def test_enable_plugin_keeps_other_keys(tmp_path):
    p = tmp_path / ".claude/settings.json"; p.parent.mkdir()
    p.write_text(json.dumps({"model": "x", "enabledPlugins": {"other@m": False}}))
    enable_plugin(tmp_path)
    assert json.loads(p.read_text()) == {"model": "x", "enabledPlugins": {"other@m": False, "3d-print@3d-print": True}}

def test_init_enables_plugin(tmp_path):
    init_project(tmp_path / "hat", "Hat")
    assert json.loads((tmp_path / "hat/.claude/settings.json").read_text())["enabledPlugins"]["3d-print@3d-print"] is True

def test_find_projects_includes_grouped_and_skips_private(tmp_path):
    for d in ("a", "group/b", "_private/c", ".hidden/d"):
        (tmp_path / d).mkdir(parents=True); (tmp_path / d / "PROJECT.md").write_text("# x")
    assert find_projects(tmp_path) == [tmp_path / "a", tmp_path / "group/b"]
```

In `test_environment.py`:

```python
def test_env_enables_plugin_in_projects_folder(env, capsys):
    code, out = run(capsys, "env")
    root = env / "projects"
    assert json.loads((root / ".claude/settings.json").read_text())["enabledPlugins"]["3d-print@3d-print"] is True
    assert checks(out)["plugin enabled here"]["ok"] is True

def test_env_projects_refreshes_old_project(env, capsys):
    old = env / "projects/group/old"; old.mkdir(parents=True); (old / "PROJECT.md").write_text("# Old")
    code, out = run(capsys, "env", "--projects")
    assert out["outputs"]["projects"] == [str(old)]
    assert (old / ".claude/settings.json").is_file() and BEGIN in (old / "CLAUDE.md").read_text()
```

- [ ] **Step 2: Run them to see them fail**

Run: `cd toolkit && uv run pytest tests/test_projectdir.py tests/test_environment.py -q`
Expected: FAIL (`enable_plugin` / `find_projects` not defined, no `--projects` flag).

- [ ] **Step 3: Implement** `enable_plugin`, `find_projects` in `projectdir.py`; call `enable_plugin(dir)` at the end of `init_project`; in `run_env` call `enable_plugin(root)` when writing (append the path to `written` when it changed), add `Check("plugin enabled here", ...)` reading the settings file, and with `projects=True` loop `find_projects(root)`. Add `--projects` to the `env` parser. Write JSON with `indent=2` and a trailing newline.

- [ ] **Step 4: Run the toolkit tests**

Run: `cd toolkit && uv run pytest -q`
Expected: all pass.

- [ ] **Step 5: Commit** `feat(toolkit): enable the plugin per folder: projects folder and each project (3dp env --projects)`

### Task 2: Install the plugin off for the user, on in the projects

**Files:**

- Modify: `.claude-plugin/plugin.json` (add `mcpServers` with the `ad5x` entry now in `.mcp.json`)
- Delete: `.mcp.json` (so this repo no longer tries to start `ad5x` on its own)
- Modify: `scripts/update-local-install.sh`
- Modify: `CLAUDE.md` (the "Keep this machine's install current" rule), `docs/getting-started.md`
- Local, not committed: remove `"ad5x"` from `.claude/settings.local.json` `enabledMcpjsonServers`
- Memory: update `plugin-updates-all-projects.md`

**Interfaces:**

- Consumes: `3dp env`, `3dp env --projects` (Task 1).
- Produces: after the script, `claude plugin list` shows `3d-print@3d-print` installed and disabled at user scope; every project folder has it enabled.

- [ ] **Step 1: Move the MCP server** into `plugin.json` as `"mcpServers": {"ad5x": {...}}` with the same command and args, delete `.mcp.json`, and run `claude plugin validate .`. Expected: passes.
- [ ] **Step 2: Extend the script.** After the install or update: `claude plugin disable 3d-print@3d-print --scope user` (ignore "already disabled"), then `uv run --quiet --project toolkit 3dp env --projects`. Print the refreshed folders. Keep the existing version-bump logic.
- [ ] **Step 3: Update `CLAUDE.md`:** the install rule says the plugin is on only in the projects folder and its projects, and that work in this repo tests with `claude --plugin-dir .`. Update `docs/getting-started.md` with one line: the plugin works only inside the projects folder. Update the memory file: replace "3dp init for each folder" with "the script runs 3dp env --projects", and add "loading in this repo is a failure".
- [ ] **Step 4: Commit, run the script and verify.** Commit `feat(install): plugin on only in the projects folder; MCP server moves into plugin.json`, then run `scripts/update-local-install.sh`. Check with the terminal `claude` and the VS Code extension's one:
  - `claude plugin list` in the session's scratchpad folder → disabled;
  - `cd ~/Documents/3d-print-projects/<a project> && claude -p "list your skills whose name starts with 3d-print"` → names them;
  - the same in the scratchpad folder and in this repo → none;
  - `claude --plugin-dir . -p "..."` in this repo → names them.
  If a project folder doesn't pick up the plugin, use the spec's fallback (`claude plugin install 3d-print@3d-print --scope project` per folder, from the script) and record it in the spec.
- [ ] **Step 5: Ask the user** to open a project folder and an unrelated one in Claude desktop's Code tab and report whether the הדפסה pane and the skills appear only in the project.

### Task 3: `3dp app`: snapshot, where, set

**Files:**

- Create: `toolkit/src/print3d/appsnap.py`
- Modify: `toolkit/src/print3d/cli.py` (an `app` group like `pane`)
- Test: `toolkit/tests/test_appsnap.py`

**Interfaces:**

- Consumes: `panestate.read_state()`, the status reader behind `3dp status`, `config.home()`.
- Produces:
  - `snapshot(pane: dict | None, build: dict | None, status: dict | None) -> dict` with keys `pane` (`title`, `stage`, `todo {who, text}`, `viewer_url` only if `https://`, else absent) or `None`; `build` (`seconds`, `total_g`, `colours`, `mapping`) or `None`; `status` (`PrinterStatus` fields, `file` cut to its base name) or `None`.
  - `3dp app snapshot [--status]` → outputs `snapshot(...)`; without `--status` the `status` key is `None` (the page keeps its last one).
  - `3dp app set --slug S --url U` writes `home()/app.json` `{slug, url, sha256}`; `sha256` covers `app/index.html` + `app/logic.js` of this plugin root (`Path(__file__).parents[3] / "app"`).
  - `3dp app where` → `{url, slug, stale}` (`stale` true when the files' hash differs from `sha256`), or `{url: null, slug: null, stale: true}` with a hint "Publish the app: see print-setup".

- [ ] **Step 1: Write the failing tests:** `test_snapshot_drops_paths_and_non_https_viewer` (pane with `project: "/Users/x/p"`, `build: "/Users/x/p/print/build.json"`, `viewer_url: "file:///x"`, `todo.reply: "כן"`; status `file: "/data/hat.gcode.3mf"` → no `project`, `build` or `viewer_url` keys, `todo == {who, text}`, `status.file == "hat.gcode.3mf"`); `test_snapshot_empty` (all `None` → `{"pane": None, "build": None, "status": None}`); `test_app_where_without_config` (`url is None`, `stale is True`); `test_app_set_then_where_not_stale`; `test_app_where_stale_after_edit` (monkeypatch the app folder to a tmp copy, edit a file after `set`); `test_cli_app_snapshot_without_status_never_polls` (patch the status reader to raise; command still `ok`). Use the `PRINT3D_HOME` and `XDG_STATE_HOME` env fixtures already in the suite.
- [ ] **Step 2:** `cd toolkit && uv run pytest tests/test_appsnap.py -q`. Expected: FAIL (module missing).
- [ ] **Step 3: Implement** `appsnap.py` and the `app` parser group. An unreachable printer is a status with `reachable: false` (as `3dp status` returns), not an error.
- [ ] **Step 4:** `cd toolkit && uv run pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit** `feat(toolkit): 3dp app snapshot/where/set: the print app's path-free snapshot`

### Task 4: The page's logic module

**Files:**

- Create: `app/logic.js` (ES module, no dependencies), `app/logic.test.mjs`

**Interfaces:**

- Consumes: the `3dp app snapshot` shape (Task 3); the `db` doc `print/now` = that shape plus `bridge_at` (ms since epoch), `status_at` (ms).
- Produces:
  - `STALE_MS = 120_000`, `HEARTBEAT_MS = 60_000`
  - `toolkitPath(installed: object) -> string | null`: from `installed_plugins.json`, the `3d-print@3d-print` entry with the latest `lastUpdated`, `installPath + "/toolkit"`.
  - `merge(prevDoc: object | null, snap: object, nowMs: number) -> object`: the next doc; keeps `prevDoc.status`/`status_at` when `snap.status` is `null`, sets `bridge_at: nowMs`.
  - `shouldWrite(prevDoc, nextDoc, nowMs) -> boolean`: true when anything but `bridge_at` differs, or `nowMs - prevDoc.bridge_at >= HEARTBEAT_MS`, or no `prevDoc`.
  - `statusDue(doc, nowMs) -> boolean`: 10 s while `status.state` is printing/paused, else 60 s, since `status_at`.
  - `viewOf(doc: object | null, nowMs: number) -> View` with `{title, stageLabel, todo: {who, text} | null, stateText, progress: number | null, layerText, remainingText, endsText, temps, slots: [{slot, colour, material, active, empty}] (slot 1 first; the page lays them right to left), error: string | null, ageText, stale: boolean, empty: "none" | "no-project" | null}`. Labels and wording as `hooks/logic.ts` and `hooks/draw.tsx` (`STAGE_LABELS`, `STATE_LABELS`, `todoOf`, `formatMinutes`, `endsAt`).

- [ ] **Step 1: Write the failing tests** (`node:test`, `assert`): `toolkitPath` picks the newest entry and returns null when missing; `merge` keeps the old status when the new snap has none; `shouldWrite` false for a same-content doc 5 s later, true 60 s later, true on a progress change; `statusDue` 10 s while printing, 60 s idle; `viewOf(null)` → `empty: "none"`; a doc with `pane: null` → `empty: "no-project"`; `status.reachable: false` → `stateText: "המדפסת לא זמינה"`; `bridge_at` 3 min old → `stale: true` and `ageText` mentions 3 minutes; a printer error → `todo.who === "user"` with the `todoOf` error text.
- [ ] **Step 2:** `node --test app/`. Expected: FAIL (module missing).
- [ ] **Step 3: Implement** `app/logic.js`. `ageText` and the stale line are good candidates for the user to write (Learning mode): offer it.
- [ ] **Step 4:** `node --test app/`. Expected: all pass.
- [ ] **Step 5: Commit** `feat(app): the print app's logic: snapshot merge, write throttle, view model`

### Task 5: The page

**Files:**

- Create: `app/index.html` (imports `./logic.js`)

**Interfaces:**

- Consumes: Task 4's exports; `claude.use("desktop")`, `claude.use("db")`.
- Produces: the published page's behaviour, below.

- [ ] **Step 1: Read** `guide` topics `pages` and `design`, and `describe_capabilities` for `db` and `desktop` with `types: true`, before writing.
- [ ] **Step 2: Write the page.** `<title>הדפסה</title>`; manifest tag `{"permissions": ["full-access", "menu-bar"]}`.
  - **Mode:** `desktop?.fs` → bridge; else viewer, with an install/open button from `desktop?.install.state()`.
  - **Bridge:** on a click on "התחל לעדכן" (or by itself when full-access is already granted) read `~/.claude/plugins/installed_plugins.json` with `desktop.fs`, get `toolkitPath`, and loop: every 5 s `desktop.childProcess.exec('/bin/zsh -lc \'uv run --quiet --project "<toolkit>" 3dp app snapshot' + (statusDue ? ' --status' : '') + '\'')`, parse the envelope, `merge`, and `db.doc("print/now").set(next)` when `shouldWrite`; one write in flight at most. If the toolkit isn't found, say so in the page ("התוסף לא מותקן במחשב הזה"). Menu-bar item: title = progress % while printing, else "הדפסה"; click → `window.show()`. Dock icon drawn on a 256 px canvas (a simple nozzle/spool mark).
  - **Viewer and bridge both** subscribe once with `onSnapshot` to `print/now` and draw `viewOf(doc, Date.now())`, re-drawn each second for the age. Sections: title and stage row; the todo card (when `who === "user"`: "ענה בצ׳אט של Claude"); printer state, progress bar, layer, time left and end time, temperatures; slots right to left with colour swatches; the error; the age line, and the stale line when `stale`. A `viewer_url` becomes a "⤢ תלת-ממד" link.
  - A 10 s timer shows "אין נתונים עדיין" if no snapshot came.
- [ ] **Step 3: Check it locally** with Playwright on a static server (`python3 -m http.server` in `app/`), stubbing `window.claude.use` to return a fake `db` with a printing doc, an empty doc and a stale doc; take screenshots of each and check everything is right-aligned and slot 1 is on the right.
- [ ] **Step 4: Commit** `feat(app): the הדפסה page: bridge on the Mac, live view everywhere else`

### Task 6: Publish, register and keep it current

**Files:**

- Modify: `skills/print-setup/SKILL.md` (new step "the הדפסה app")
- Modify: `docs/getting-started.md`, `docs/printing.md`

**Interfaces:**

- Consumes: `3dp app where`, `3dp app set` (Task 3).

- [ ] **Step 1: Publish** with `publish_files` (`index.html` and `logic.js` from `app/`, title "הדפסה", icon "printer"), then `declare_capabilities` with `{db: {rules: [{path: "print", read: "owner", write: "owner"}]}, desktop: {}}`, then `3dp app set --slug <slug> --url <url>`. `3dp app where` → `stale: false`.
- [ ] **Step 2: Add the print-setup step:** when `3dp app where` says `stale` (or no URL), publish (or republish with `base_version` from `list_files`) `${CLAUDE_PLUGIN_ROOT}/app/`, declare, run `3dp app set`, then give the user the URL with two lines: install it from Claude desktop (artifact menu → Install as app) and open the same link on the phone. Read-only otherwise.
- [ ] **Step 3: Docs:** getting-started gets "install the הדפסה app" (two lines); printing.md says the app is view-only and shows how old its data is.
- [ ] **Step 4: Commit** `feat(print-setup): publish and register the הדפסה app`

### Task 7: The pane's ↗ button

**Files:**

- Modify: `hooks/register.tsx` (`openApp` action, app URL read once like `statePath`), `hooks/draw.tsx` (a `↗ אפליקציה` button in the pane's header row, row-reverse), `hooks/register.test.tsx`

**Interfaces:**

- Consumes: `3dp app where` (Task 3).
- Produces: `Actions.openApp: () => void`.

- [ ] **Step 1: Write the failing tests** in `register.test.tsx`, stubbing `process.run` per argv: the button is drawn when `3dp app where` returns an `https://` URL and not when it returns null; pressing it runs `['open', '-a', 'הדפסה']` and, when that exits non-zero, `['open', '<url>']`; a non-https URL never reaches `open`.
- [ ] **Step 2:** `claude plugin test .`. Expected: FAIL.
- [ ] **Step 3: Implement.** Confirm on this Mac the installed app's name for `open -a` (after Task 6's install); if it differs from the page title, use that name.
- [ ] **Step 4:** `claude plugin validate . && tsc -p . && claude plugin test .`. Expected: no errors, tests pass.
- [ ] **Step 5: Commit** `feat(pane): ↗ opens the הדפסה app (installed app, else the browser)`, then `scripts/update-local-install.sh`.

### Task 8: End-to-end check

- [ ] **Step 1:** With the installed app open on the Mac and a print running (or, with no print, the idle printer), check the browser copy updates within 15 s and shows the age.
- [ ] **Step 2: Ask the user** to open the URL in the Claude phone app and report whether it updates live; if it only refreshes on reopen, note it in `docs/printing.md`.
- [ ] **Step 3:** Quit the Mac app; after 2 minutes the browser copy shows "האפליקציה במק לא מעדכנת".
- [ ] **Step 4:** Mark the spec's status "built" and commit.
