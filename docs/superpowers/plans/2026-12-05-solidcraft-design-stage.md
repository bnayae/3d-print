# SolidCraft design stage and minimal print pane — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Design parts live in SolidCraft through its MCP server, with the printer's loaded filaments as SolidCraft materials, hand the parts to `prep-print`, and shrink the print pane to monitoring plus one "open in SolidCraft" button.

**Architecture:** A toolkit module `print3d.solidcraft` finds SolidCraft's CLI, launches its MCP server (`python -m print3d.solidcraft`, wired in `plugin.json`), and turns the printer's slots into a material plan (`3dp solidcraft-materials`). A new `print-design` skill drives SolidCraft with that plan and our printing rules (`references/design-for-print.md`). The hooks module's pane keeps only status and a SolidCraft button that asks Claude, through a chat message, to open the design.

**Tech Stack:** Python 3 toolkit (`uv run pytest` in `toolkit/`), TSX hooks module (`claude plugin validate .`, `claude plugin test .`), Markdown skills, SolidCraft 0.55.0 MCP server (external program).

**Spec:** `docs/superpowers/specs/2026-12-05-solidcraft-design-stage-design.md`

## Before Task 1

The working tree holds an uncommitted, finished change: Hebrew-by-default replies and `hooks/rtl.tsx` (plugin 0.2.31). With the user's OK, commit it on its own first (`feat: replies in Hebrew, drawn right to left`), so this plan's commits stay separate.

## Global Constraints

- SolidCraft is an **external program the user installs**: never bundle, vendor or copy its code or guides. Its guides are read at run time with `skill_reference`.
- Per-folder only: SolidCraft's server is reached **only** through the plugin's `mcpServers`. Never run `solidcraft-cli mcp setup`, never write `~/.claude.json`.
- `INSTALL_HINT = "Install SolidCraft from https://solidcraft.io (or set SOLIDCRAFT_CLI to its solidcraft-cli path)"`.
- Default CLI path: `/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli`; bundle id `io.tangencylabs.solidcraft`.
- Material names: `חריץ <n> · <material> · <colour name>`, e.g. `חריץ 2 · PLA · אדום`. Densities (g/cm³): PLA 1.24, PETG 1.27, ABS 1.04, ASA 1.07, TPU 1.21; any other or empty material: 1.24.
- Every UI string is Hebrew and right to left; rows `flexDirection="row-reverse"`, column boxes `alignItems="flex-end"`.
- Never pass secrets (serial, check code) to SolidCraft or into a design file.
- Each task's commit bumps the patch version in `.claude-plugin/plugin.json` (`0.2.31` → `0.2.32` → …).
- No bare IDs in docs or messages: always the title with the ID.

## Review Focus

1. **SolidCraft not installed:** the MCP launcher exits 1 with `INSTALL_HINT` on stderr (nothing on stdout, which is the MCP channel), and `3dp env` reports a failed `SolidCraft` check; the rest of the plugin keeps working. Tests in Task 1.
2. **A projects folder with spaces or Hebrew** (`~/Documents/3d print/פרויקטים`): `--allow-path` reaches SolidCraft as one argv element, with no shell in between. Test in Task 1.
3. **Printer unreachable or off while syncing materials:** `3dp solidcraft-materials` exits 3 with a hint, and the skill goes on with the materials the design already has. Test in Task 2.
4. **Empty slots, unknown material, a spool swapped since the last sync:** empty slots get no material; an unknown material gets density 1.24 and its own label (or `?`); a swapped spool becomes an `edit` of the slot's existing material, never a second material for the same slot. Tests in Task 2.
5. **The SolidCraft button with no project, or a project with no design yet:** no project → no button; a project without `source/*.sc` still sends the message, and Claude starts a new design. Tests in Task 4; skill text in Task 3.

---

### Task 1: Find SolidCraft and launch its MCP server from the plugin

**Files:**
- Create: `toolkit/src/print3d/solidcraft.py`
- Modify: `.claude-plugin/plugin.json` (add `mcpServers.solidcraft`; bump version)
- Modify: `toolkit/src/print3d/environment.py` (`_solidcraft_check`, added to `checks` in `run_env`)
- Modify: `UPSTREAMS.md` (SolidCraft entry)
- Test: `toolkit/tests/test_solidcraft.py`, `toolkit/tests/test_environment.py`

**Interfaces:**
- Produces: `find_cli(env: Mapping[str, str] = os.environ, run=subprocess.run) -> Path` (raises `EnvironmentProblem(..., hint=INSTALL_HINT)`); `mcp_argv(cli: Path, projects: Path) -> list[str]`; `main() -> None` (module entry: `python -m print3d.solidcraft`); constants `MAC_CLI`, `BUNDLE_ID`, `INSTALL_HINT`.

- [ ] **Step 1: Write the failing tests** in `toolkit/tests/test_solidcraft.py`:

```python
def test_find_cli_prefers_the_env_override(tmp_path):
    cli = tmp_path / "solidcraft-cli"; cli.write_text("")
    assert solidcraft.find_cli({"SOLIDCRAFT_CLI": str(cli)}) == cli

def test_find_cli_override_to_a_missing_file_fails_with_the_hint(tmp_path):
    with pytest.raises(EnvironmentProblem) as e:
        solidcraft.find_cli({"SOLIDCRAFT_CLI": str(tmp_path / "nope")})
    assert "solidcraft.io" in e.value.hint

def test_find_cli_falls_back_to_spotlight(tmp_path, monkeypatch):
    monkeypatch.setattr(solidcraft, "MAC_CLI", tmp_path / "missing")
    app = tmp_path / "Apps" / "SolidCraft.app"; (app / "Contents/MacOS").mkdir(parents=True)
    (app / "Contents/MacOS/solidcraft-cli").write_text("")
    run = lambda argv, **kw: subprocess.CompletedProcess(argv, 0, stdout=f"{app}\n", stderr="")
    assert solidcraft.find_cli({}, run=run) == app / "Contents/MacOS/solidcraft-cli"

def test_find_cli_not_installed(tmp_path, monkeypatch):
    monkeypatch.setattr(solidcraft, "MAC_CLI", tmp_path / "missing")
    run = lambda argv, **kw: subprocess.CompletedProcess(argv, 0, stdout="", stderr="")
    with pytest.raises(EnvironmentProblem):
        solidcraft.find_cli({}, run=run)

def test_mcp_argv_allows_the_projects_folder_as_one_argument():
    projects = Path("/Users/x/Documents/3d print/פרויקטים")
    assert solidcraft.mcp_argv(Path("/A/solidcraft-cli"), projects) == \
        ["/A/solidcraft-cli", "mcp", "--allow-path", str(projects)]

def test_main_without_solidcraft_exits_1_with_the_hint_on_stderr(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("SOLIDCRAFT_CLI", str(tmp_path / "nope"))
    with pytest.raises(SystemExit) as e:
        solidcraft.main()
    out = capsys.readouterr()
    assert e.value.code == 1 and out.out == "" and "solidcraft.io" in out.err

def test_main_execs_the_server(monkeypatch, tmp_path):
    cli = tmp_path / "solidcraft-cli"; cli.write_text("")
    monkeypatch.setenv("SOLIDCRAFT_CLI", str(cli)); monkeypatch.setenv("PROJECTS_DIR", str(tmp_path / "p"))
    calls = []
    monkeypatch.setattr(os, "execv", lambda path, argv: calls.append((path, argv)))
    solidcraft.main()
    assert calls == [(str(cli), [str(cli), "mcp", "--allow-path", str(tmp_path / "p")])]
```

and in `toolkit/tests/test_environment.py` (the `env` fixture also sets `SOLIDCRAFT_CLI` to `tmp_path / "missing-solidcraft"`):

```python
def test_env_reports_solidcraft(env, capsys, tmp_path, monkeypatch):
    _, out = run(capsys, "env", "--check")
    c = checks(out)["SolidCraft"]
    assert not c["ok"] and "solidcraft.io" in c["fix"]
    cli = tmp_path / "solidcraft-cli"; cli.write_text("")
    monkeypatch.setenv("SOLIDCRAFT_CLI", str(cli))
    _, out = run(capsys, "env", "--check")
    assert checks(out)["SolidCraft"]["ok"] and checks(out)["SolidCraft"]["detail"] == str(cli)
```

- [ ] **Step 2: Run them to make sure they fail.** Run: `cd toolkit && uv run pytest tests/test_solidcraft.py tests/test_environment.py -q`. Expected: FAIL (`No module named print3d.solidcraft`, no `SolidCraft` check).

- [ ] **Step 3: Implement `toolkit/src/print3d/solidcraft.py`.**
  - `find_cli` order: `SOLIDCRAFT_CLI` (must be an existing file, else `EnvironmentProblem`), then `MAC_CLI` if it exists, then `run(["mdfind", f"kMDItemCFBundleIdentifier == '{BUNDLE_ID}'"], capture_output=True, text=True, timeout=10)`, taking the first line's `Contents/MacOS/solidcraft-cli` that exists. Otherwise `EnvironmentProblem("SolidCraft was not found", hint=INSTALL_HINT)`.
  - `main()`: `cli = find_cli()`; `os.execv(str(cli), mcp_argv(cli, projects_dir()))`. On `Print3dError`: write `f"{e}. {e.hint}"` to stderr and `sys.exit(1)`. Add `if __name__ == "__main__": main()`.
  - Module docstring: launches SolidCraft's MCP server for the plugin; stdout belongs to MCP, so nothing is printed there.

- [ ] **Step 4: Add `_solidcraft_check() -> Check`** to `environment.py`, mirroring `_orca_check`: `Check("SolidCraft", True, str(path))`, or `Check("SolidCraft", False, str(e), e.hint)`. Append it to `checks` after `_orca_check()`.

- [ ] **Step 5: Run the tests to make sure they pass.** Run: `cd toolkit && uv run pytest -q`. Expected: all pass.

- [ ] **Step 6: Wire the server and record the upstream.**
  - In `.claude-plugin/plugin.json`, add `"solidcraft": {"command": "uv", "args": ["run", "--project", "${CLAUDE_PLUGIN_ROOT}/toolkit", "python", "-m", "print3d.solidcraft"]}` next to `ad5x`, and bump the version.
  - In `UPSTREAMS.md`, add SolidCraft: site https://solidcraft.io, licence MIT and Apache-2.0 as shipped in the app (`Contents/Resources/Licenses`), 0.55.0 @ `021f71592a29`, checked 2026-12-05, use **external program** (no code taken; guides read at run time). Watch for: a printer connection or slicer; `print_face` and export changes; MCP path rules; guide changes.
  - Run: `claude plugin validate .`. Expected: passes, and lists the `solidcraft` server.

- [ ] **Step 7: Commit.**

```bash
git add toolkit/src/print3d/solidcraft.py toolkit/src/print3d/environment.py toolkit/tests/test_solidcraft.py toolkit/tests/test_environment.py .claude-plugin/plugin.json UPSTREAMS.md
git commit -m "feat: connect SolidCraft's MCP server through the plugin, and check for it in setup"
```

---

### Task 2: The printer's filaments as a SolidCraft material plan

**Files:**
- Modify: `toolkit/src/print3d/solidcraft.py` (`DENSITY`, `COLOUR_NAMES`, `colour_name`, `material_name`, `plan_materials`)
- Modify: `toolkit/src/print3d/cli.py` (subcommand `solidcraft-materials`)
- Modify: `.claude-plugin/plugin.json` (version)
- Test: `toolkit/tests/test_solidcraft.py`, `toolkit/tests/test_cli.py`

**Interfaces:**
- Consumes: `status.read_status(cfg) -> dict` (`reachable`, `slots: [{slot, colour, material, has_filament}]`).
- Produces: `colour_name(hex: str) -> str`; `material_name(slot: int, material: str, colour: str) -> str`; `plan_materials(slots: list[dict], existing: list[str]) -> list[dict]`. Each item is `{"op": "create" | "edit", "slot": int, "name": str, "color": "#RRGGBB", "density_g_cm3": float}`, and an `edit` also has `"material": <existing name>`. The items map one-to-one onto SolidCraft's `material.create {name, density_g_cm3, color}` and `material.edit {material, name, density_g_cm3, color}`.
- CLI: `3dp solidcraft-materials [--existing NAME]...` → outputs `{"materials": [...plan...]}`.

- [ ] **Step 1: Write the failing tests.**

```python
def test_colour_name_matches_the_pane():
    assert solidcraft.colour_name("#067749") == "ירוק"
    assert solidcraft.colour_name("#FFFFFF") == "לבן"
    assert solidcraft.colour_name("not-a-colour") == "not-a-colour"

def test_material_name():
    assert solidcraft.material_name(2, "PLA", "#C81E28") == "חריץ 2 · PLA · אדום"
    assert solidcraft.material_name(3, "", "#000000") == "חריץ 3 · ? · שחור"

SLOTS = [{"slot": 1, "colour": "#FFFFFF", "material": "PLA", "has_filament": True},
         {"slot": 2, "colour": "#1E50C8", "material": "PETG", "has_filament": True},
         {"slot": 3, "colour": "#C81E28", "material": "PLA", "has_filament": False},
         {"slot": 4, "colour": "#808080", "material": "Silk", "has_filament": True}]

def test_plan_creates_one_material_per_loaded_slot():
    plan = solidcraft.plan_materials(SLOTS, existing=["Default", "PLA"])
    assert [(m["op"], m["slot"], m["name"]) for m in plan] == [
        ("create", 1, "חריץ 1 · PLA · לבן"), ("create", 2, "חריץ 2 · PETG · כחול"),
        ("create", 4, "חריץ 4 · Silk · אפור")]
    assert [m["density_g_cm3"] for m in plan] == [1.24, 1.27, 1.24]
    assert plan[1]["color"] == "#1E50C8"

def test_a_swapped_spool_edits_the_slots_material_in_place():
    plan = solidcraft.plan_materials(SLOTS[:1], existing=["חריץ 1 · PLA · אדום", "חריץ 2 · PLA · לבן"])
    assert plan == [{"op": "edit", "slot": 1, "material": "חריץ 1 · PLA · אדום", "name": "חריץ 1 · PLA · לבן",
                     "color": "#FFFFFF", "density_g_cm3": 1.24}]
```

In `toolkit/tests/test_cli.py` (monkeypatch `cli.status.read_status` and `cli.load_printer_config`):

```python
def test_solidcraft_materials_reads_the_printer(monkeypatch, capsys):
    monkeypatch.setattr(cli, "load_printer_config", lambda: None)
    monkeypatch.setattr(cli.status, "read_status", lambda cfg: {"reachable": True, "slots": SLOTS_1})
    code, out = run(capsys, "solidcraft-materials", "--existing", "חריץ 1 · PLA · אדום")
    assert code == 0 and out["outputs"]["materials"][0]["op"] == "edit"

def test_solidcraft_materials_with_the_printer_off(monkeypatch, capsys):
    monkeypatch.setattr(cli, "load_printer_config", lambda: None)
    monkeypatch.setattr(cli.status, "read_status", lambda cfg: {"reachable": False, "state": "unreachable"})
    code, out = run(capsys, "solidcraft-materials")
    assert code == 3 and not out["ok"] and out["hint"]
```

(`run` is the same helper as in `test_environment.py`; `SLOTS_1` is one loaded white PLA slot 1.)

- [ ] **Step 2: Run them to make sure they fail.** Run: `cd toolkit && uv run pytest tests/test_solidcraft.py tests/test_cli.py -q`. Expected: FAIL on the new names.

- [ ] **Step 3: Implement in `solidcraft.py`.**
  - `COLOUR_NAMES` and `colour_name`: the same table and the same weighted distance (`2·Δr² + 4·Δg² + 3·Δb²`) as `colourName` in `hooks/logic.ts`, with a comment that the two must stay in step.
  - `DENSITY = {"PLA": 1.24, "PETG": 1.27, "ABS": 1.04, "ASA": 1.07, "TPU": 1.21}`, looked up on the upper-cased material, default 1.24.
  - `plan_materials`: skip slots with `has_filament` false. An existing name starting with `f"חריץ {n} ·"` makes that slot an `edit` of it; otherwise `create`. The colour is upper-cased `#RRGGBB`.

- [ ] **Step 4: Add the CLI subcommand.** `solidcraft-materials` with `--existing` (`action="append"`, default `[]`). It calls `status.read_status(load_printer_config())`. If not `reachable`, raise `EnvironmentProblem("The printer is not reachable, so the filaments can't be read", hint="Keep the materials the design already has; sync again when the printer is on.")`. Otherwise return `{"materials": plan_materials(status["slots"], a.existing)}`.

- [ ] **Step 5: Run all toolkit tests.** Run: `cd toolkit && uv run pytest -q`. Expected: all pass.

- [ ] **Step 6: Commit** (with the version bump).

```bash
git add toolkit/src/print3d/solidcraft.py toolkit/src/print3d/cli.py toolkit/tests/test_solidcraft.py toolkit/tests/test_cli.py .claude-plugin/plugin.json
git commit -m "feat: turn the printer's loaded filaments into SolidCraft materials"
```

---

### Task 3: The `print-design` skill and our printing rules

**Files:**
- Create: `skills/print-design/SKILL.md`
- Create: `skills/print-design/references/design-for-print.md`
- Modify: `skills/print-project/SKILL.md` (routing; move the **Colours** and **Grips between parts** bullets out, leave a one-line pointer)
- Modify: `skills/print-setup/SKILL.md` (the SolidCraft check: what it means, its fix)
- Modify: `user-skills/install-3d-print/SKILL.md` (step 4 also reports whether SolidCraft is installed)
- Modify: `toolkit/src/print3d/environment.py` (`PROJECTS_CLAUDE_MD`: add `print-design` to the skills line); `toolkit/src/print3d/projectdir.py` (`PROJECT_CLAUDE_MD` line 2 lists `print-design`)
- Modify: `README.md` (one line: design with SolidCraft), `.claude-plugin/plugin.json` (version)
- Test: `toolkit/tests/test_environment.py`

**Interfaces:**
- Consumes: the `solidcraft` MCP server (Task 1), `3dp solidcraft-materials` (Task 2), SolidCraft tools `version`, `skill_reference`, `inspect_design`, `batch`, `measure`, `screenshot`, `save`, `open`, `call_command` (`material.create`, `material.edit`, `material.list`, `material.assign`, `body.print_face`, `body.print_faces`, `file.export_stl`), and the pane message `print-pane: {"action":"open-solidcraft","project":"<abs path>"}` (Task 4).
- Produces: the skill name `print-design`, which Task 4's docs and `prep-print` refer to.

- [ ] **Step 1: Write the failing test** in `test_environment.py`:

```python
def test_projects_claude_md_lists_print_design(env, capsys):
    run(capsys, "env")
    assert "`print-design`" in (env / "projects" / "CLAUDE.md").read_text()
```

- [ ] **Step 2: Run it to make sure it fails.** Run: `cd toolkit && uv run pytest tests/test_environment.py -q`. Expected: FAIL.

- [ ] **Step 3: Write `skills/print-design/SKILL.md`** from spec sections 2 and 2a. It needs:
  - **Frontmatter:** `name: print-design`. The description is in the style of the other skills: English triggers ("design a …", "make me a …", "change the design", "make it thicker/bigger", "open the design in SolidCraft") and Hebrew ones ("תעצב", "תכין לי מודל של", "תשנה את העיצוב", "פתח את העיצוב ב-SolidCraft").
  - **Ground rules:** the same language-and-people bullets as `print-project`, copied word for word. No technical steps for the user. "This" means SolidCraft's current selection, which arrives with every reply. Never `new_design` or `open` over unsaved work without asking.
  - **Step 0, open live:**
    - `open -a SolidCraft "<newest source/*.sc>"`, or `open -a SolidCraft` when there is none, **before** any SolidCraft MCP call.
    - Then `version`: if `mode` is headless, wait a few seconds and call it again once. If it's still headless, say plainly that the window isn't connected, and work headless.
    - If the session already has headless work, `save` it to `source/`, `open -a` the file, and continue live.
  - **Step 1, brief:** numbers into `SPEC.md` **Decisions**.
  - **Step 2, load filaments:**
    - `material.list`, then `uv run --project "${CLAUDE_PLUGIN_ROOT}/toolkit" 3dp solidcraft-materials --existing "<name>"...` with every `חריץ` name.
    - Apply each item with `material.create` or `material.edit`, and report which parts changed colour.
    - Exit 3 (printer off) → keep the existing materials and say so.
  - **Step 3, build:**
    - `skill_reference {"skill":"solidcraft-modeling"}` (and `solidcraft-editing` for changes), then its workflow.
    - One body per colour, named by role, with `material.assign` to a slot material.
  - **Step 4, check:**
    - Every rule in `references/design-for-print.md`.
    - `body.print_face` for each body, then `body.print_faces` (`all_set: true`).
  - **Step 5, show and iterate:** a `screenshot`, then ask for changes.
  - **Step 6, save and export:**
    - `save` to `source/<name>.sc`.
    - `call_command {"id":"file.export_stl","params":{"path":".../source/<name>-<body>.stl","bodies":["<body>"],"lay_on_print_faces":true}}` per body (`file.export` has no `bodies` option; `file.export_stl` does, checked 2026-12-05). Parts that print together as one multi-colour object are exported without `lay_on_print_faces`, in model coordinates.
    - `measure {}` gives each body's `material` and `mass_g`. The slot is the number after `חריץ` in the material name, and the colour is that material's colour from `material.list`.
    - A body with no slot material: ask before export.
    - Update `PROJECT.md` and `log.md`.
  - **Step 7, hand off to `prep-print`:** `--part "<stl>:<body>:<filament index>"`, `--colour` per filament, `--slots` from the materials.
  - **The pane message:** a message with `print-pane: {"action":"open-solidcraft", ...}` starts at Step 0 for that project. Without a design file, start a new design after asking what to make.

- [ ] **Step 4: Write `skills/print-design/references/design-for-print.md`** from spec section 3: the machine; walls and small details; fits; overhangs and the first layer. Then the **Colours** and **Grips between parts** bullets moved verbatim from `skills/print-project/SKILL.md`. In `print-project`, replace them with: "Colours and grips: follow `../print-design/references/design-for-print.md`, for designs and downloaded models alike." Change the "find a model, or design one" routing to name `print-design` for design.

- [ ] **Step 5: Update setup texts.**
  - `print-setup`: a ❌ SolidCraft check → give the user the link (solidcraft.io) and say it's needed for designing, not for printing downloaded models.
  - `install-3d-print` step 4: add "and whether SolidCraft is installed (`3dp env --check`'s SolidCraft line)".
  - `PROJECTS_CLAUDE_MD` and `PROJECT_CLAUDE_MD`: add `print-design` ("design in SolidCraft") to their skill lists.
  - `README.md`: one line under what the plugin does.

- [ ] **Step 6: Verify.** Run: `cd toolkit && uv run pytest -q && cd .. && claude plugin validate .`. Expected: tests pass, and validation lists the `print-design` skill.

- [ ] **Step 7: Commit** (with the version bump).

```bash
git add skills/ user-skills/ toolkit/src/print3d/environment.py toolkit/src/print3d/projectdir.py toolkit/tests/test_environment.py README.md .claude-plugin/plugin.json
git commit -m "feat(skills): print-design, live in SolidCraft with the printer's filaments as materials"
```

---

### Task 4: The minimal print pane

**Files:**
- Modify: `hooks/draw.tsx` (`drawPane`, `drawWidget`, `Actions`, `ViewModel`; remove `todoCard`, `slicerNotice`, `stages`, `openLinks`, `slotsBox`, `readyCard`)
- Modify: `hooks/logic.ts` (add `solidcraftMessage`; remove helpers no longer used: `printMessage`, `useSlicerMessage`, `printBlocker`, `slotUse`, `slotsAlt`, `spoolsSvg`, `dotsSvg`, `swatchSvg`, `slotLabel` and any other the compiler reports unused)
- Modify: `hooks/register.tsx` (actions; remove `checkSlicer`, `openSlicer`, `sendPrint`, the atoms `plateClear`, `mapping`, `sentFor`, `collapsed`, and the user's-turn pop-up; keep the pop-ups on printer finish and error)
- Modify: `types/index.d.ts` (drop the removed state from `PluginState` and `Snapshot.slicerChanged`)
- Modify: `hooks/register.test.tsx`
- Modify docs and rules that name the removed **הדפס** button: `CLAUDE.md` (the print pane bullet), `PROJECTS_CLAUDE_MD` in `toolkit/src/print3d/environment.py`, `skills/prep-print/SKILL.md` ("The pane's Print button" section, the `--todo-reply "הדפס"` pane line, the OrcaSlicer pane-button text in "Changes in OrcaSlicer" → "Claude opens it in OrcaSlicer when asked"), `skills/prep-print/references/ready-to-print.md` if it names the button, `docs/printing.md` ("The print pane" section)
- Modify: `.claude-plugin/plugin.json` (version)

**Interfaces:**
- Consumes: the skill's handling of `open-solidcraft` (Task 3).
- Produces: `solidcraftMessage(project: string): string` →
  `פתח את העיצוב ב-SolidCraft (מחלונית ההדפסה).\nprint-pane: {"action":"open-solidcraft","project":"<project>"}` (the JSON via `JSON.stringify`). `Actions` becomes `{ openApp, openSolidcraft, fix }`.

- [ ] **Step 1: Rewrite the pane tests.**
  - **Delete** the tests of removed parts: the stage tracker, the model section, ready card, print toggle and sending, the empty-slot refusal, the todo reply, the colour pickers, all slot tests, the OrcaSlicer tests, and "pops up when it becomes the user's turn".
  - **Keep** status, unreachable, band, toast, broken toolkit, finish and error pop-ups, and the app-button tests.
  - **Add:**

```tsx
test('the SolidCraft button asks Claude to open the design', async ($, on) => {
  const w = world(on, { pane: { stage: 'model' } })
  const ui = await open($)
  await ui.press({ key: 'open-solidcraft' })
  expect(w.sent).toEqual([solidcraftMessage('/p/hat')])
  await ui.unmount()
})

test('no project: no SolidCraft button', async ($, on) => {
  world(on, {})
  const ui = await open($)
  expect(await ui.find({ key: 'open-solidcraft' })).toBeUndefined()
  await ui.unmount()
})

test('the pane is only status: no stages, slots, ready card or OrcaSlicer button', async ($, on) => {
  world(on, { pane: { stage: 'ready', build: BUILD }, build: BUILD_JSON })
  const ui = await open($)
  for (const key of ['stages', 'slots', 'ready', 'print', 'open-slicer', 'todo'])
    expect(await ui.find({ key }), key).toBeUndefined()
  await ui.unmount()
})

test('while printing: state, layer N of M, progress % and time left', async ($, on) => {
  world(on, { pane: { stage: 'printing' }, status: PRINTING })  // PRINTING: progress 0.41, layer 30, layers 123
  const ui = await open($)
  expect(await ui.find({ type: 'Text', text: /שכבה 30\/123/ })).toBeDefined()
  expect(await ui.find({ type: 'Progress' })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /עוד/ })).toBeDefined()
  await ui.unmount()
})

test('an error shows the fix button in the status card', async ($, on) => {
  const w = world(on, { pane: { stage: 'printing' }, status: { ...PRINTING, error: 'E0103' } })
  const ui = await open($)
  await ui.press({ key: 'fix' })
  expect(w.sent).toEqual([fixMessage('E0103')])
  await ui.unmount()
})
```

  - **Update the right-to-left guard test** so it checks `header` with `flexDirection` `row-reverse`, and `status` with `alignItems` `flex-end`.
  - Adjust `world`'s option names to the existing helper where they differ.

- [ ] **Step 2: Run them to make sure they fail.** Run: `claude plugin test .`. Expected: the new tests FAIL (no `open-solidcraft` key, removed parts still drawn).

- [ ] **Step 3: Implement.**
  - **Pane:** `drawPane` is `header` (title, `open-solidcraft` Button labelled `↗ SolidCraft` only when `m.pane` exists, the app button), then `statusBox`, then `ageLine`.
  - **Status box:** a column with `alignItems="flex-end"` and key `status`. When `status.error` is set, it holds the `fix` Button (`תקן את זה`).
  - **Widget:** `drawWidget` shows the progress bar only.
  - **Actions:** `openSolidcraft: () => void $.prompt.submit({ text: solidcraftMessage(s.pane.project) })`.
  - **Clean-up:** remove the dead code and state listed under Files.

- [ ] **Step 4: Run hook checks.** Run: `claude plugin validate . && claude plugin test .`. Expected: validation passes with no new warnings, all tests pass.

- [ ] **Step 5: Update the rules and docs listed under Files.**
  - The start OK is the user's reply in the chat only.
  - The pane's buttons are **↗ SolidCraft** (opens the design through Claude), **תקן את זה** and **↗ אפליקציה**.
  - Run: `grep -rn "הדפס\*\*\|לחץ הדפס\|Print button\|השתמש בשינויים" CLAUDE.md skills docs toolkit/src`. Expected: no line still describes the pane's Print button or the OrcaSlicer notice.
  - Run: `cd toolkit && uv run pytest -q`. Expected: pass.

- [ ] **Step 6: Commit** (with the version bump).

```bash
git add hooks/ types/index.d.ts CLAUDE.md skills/prep-print docs/printing.md toolkit/src/print3d/environment.py .claude-plugin/plugin.json
git commit -m "feat(pane): only the print status and an open-in-SolidCraft button"
```

---

### Task 5: Ship and check live

**Files:** none changed (unless a check fails; fix in the owning task's files).

- [ ] **Step 1: Ship to the projects** (CLAUDE.md "Shipping a change to the projects"):
  - `claude plugin marketplace update 3d-print`
  - Then `claude plugin update 3d-print@3d-print --scope project` in the projects folder and in the project used for the check.
  - Then `uv run --project toolkit 3dp env --projects`.
  - Expected: the versions match `plugin.json`.

- [ ] **Step 2: Live check** (needs SolidCraft open, not the printer). In a fresh Claude session in a project folder:
  1. `/mcp` lists `solidcraft` as connected.
  2. "Design a 30 mm test cube" → SolidCraft's `version` reports the app mode (bridged), and the cube appears in the window.
  3. The slot materials appear in SolidCraft's Physical Material menu; assigning one colours the cube. This reads the printer and works while it prints.
  4. `save` and the STL export land in the project's `source/`. This confirms that `--allow-path` holds when bridged. If it doesn't, record what the app needs in the spec and fix Task 1's launcher.
  5. The pane shows only status and **↗ SolidCraft**; pressing it brings the design up through Claude.
  6. Hebrew replies are drawn right to left.
  Report each result to the user.

- [ ] **Step 3: First print through this path** waits until the printer is free. It goes `print-design` → `prep-print` → one OK, and is recorded in the project's `log.md`.
