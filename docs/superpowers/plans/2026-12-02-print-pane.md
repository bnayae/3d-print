# Print Pane Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Hebrew "הדפסה" pane beside the chat that shows the stage, whose turn it is, a turning model picture, the four slots and live print status, and lets the user choose filaments and press Print, which reaches Claude as a chat message.

**Architecture:** The Python toolkit gains three read/write pieces: `3dp status` (printer state as JSON), `3dp pane` (the small `pane.json` state file the skills write), and pane views (shaded SVG pictures written by `3dp preview`). A hooks module in the plugin (`hooks/`) polls those, draws the pane, the band and toasts, and sends button presses to Claude with `$.prompt.submit`. The skills write `pane.json` at each stage, and treat the pane's Print message as the start OK.

**Tech Stack:** Python 3 (numpy, existing toolkit, pytest via `uv run pytest` in `toolkit/`); TypeScript/TSX hooks module against `claude-code` types (`claude plugin validate`, `tsc`, `claude plugin test`).

**Spec:** `docs/superpowers/specs/2026-12-02-print-pane-design.md`

## Global Constraints

- Pane title `הדפסה`; every UI string in Hebrew, with `dir="rtl"` on Text.
- The module never calls a printer tool or the printer; actions go to Claude through `$.prompt.submit`.
- Svg `source` at most 131,072 characters; each view file under `MAX_SVG_CHARS = 120_000`.
- Views: azimuths `0, 45, …, 315` at elevation `25°`, plus `top`; one shared scale.
- Polling: `pane.json` every 3 s; `3dp status` every 10 s while printing or paused, every 60 s otherwise.
- Stages, in order: `idea, model, size, slice, ready, printing, feedback`, shown as רעיון, מודל, גודל, חיתוך, מוכן להדפסה, הדפסה, משוב.
- State file: `$XDG_STATE_HOME/3d-print/pane.json`, default `~/.local/state/3d-print/pane.json`.
- No secrets (serial, check code) in any output, file or state.
- The Print message's first line is Hebrew; its second line is `print-pane: <json>` with `action`, `project`, `mapping` (`[{tool, slot}]`, tool 0-based, slot 1-based) and `plate_clear`.

## Review Focus

- **Printer off or unreachable:** the pane shows "המדפסת לא זמינה" with the age of the last values; no exception, and no toast storm. Covered by a Task 1 test and a Task 5 test.
- **Old `pane.json` from another project or a deleted folder:** the pane shows the project title and a "no picture yet" line; it doesn't crash. Covered by a Task 4 test (missing views).
- **Pressing Print twice, or after the stage moved on:** only one message is sent per ready state. Covered by a Task 5 test.
- **A chosen slot that is empty:** the Select marks it "ריק" and Print refuses with a toast. Covered by a Task 5 test.
- **Warm-up slot quirk ("F4: `currentLoadSlot` shows the previous slot during warm-up"):** `active_slot` is null until layer 1. Covered by a Task 1 test.

---

### Task 1: `3dp status` and build.json colours/slots

**Files:**
- Create: `toolkit/src/print3d/status.py`
- Modify: `toolkit/src/print3d/cli.py` (new `status` command; `build` gains `--slots`)
- Modify: `toolkit/src/print3d/pipeline.py:build_all` (write `colours`, mapping from slots)
- Test: `toolkit/tests/test_status.py`, `toolkit/tests/test_cli.py`

**Interfaces:**
- Produces: `parse_status(detail: dict, checked_at: str) -> dict` and `unreachable(checked_at: str, reason: str) -> dict` in `print3d.status`. The keys are as in the spec (`reachable, state, progress, layer, layers, elapsed_s, remaining_s, nozzle, bed, error, file, slots, active_slot, checked_at`, plus `reason` when unreachable); a missing field is left out.
- Produces: `read_status(cfg: PrinterConfig, http: HttpClient | None = None) -> dict`, which never raises `PrinterUnreachable`.
- Produces: `3dp status` → envelope `outputs` = that dict.
- Produces: build.json gains `"colours": ["#RRGGBB", …]`; `"mapping"` uses `--slots` when given (`--slots 1,3` → `[{"tool":0,"slot":1},{"tool":1,"slot":3}]`).

- [ ] **Step 1: Write failing tests** in `test_status.py`:
  - `test_printing_fields`: detail `{"status":"printing","printProgress":0.41,"printLayer":30,"targetPrintLayer":123,"printDuration":2400,"estimatedTime":540,"rightTemp":218,"rightTargetTemp":220,"platTemp":60,"platTargetTemp":60,"printFileName":"hat.gcode.3mf","errorCode":"","matlStationInfo":{"currentSlot":2,"slotInfos":[{"slotId":1,"hasFilament":True,"materialName":"PLA","materialColor":"#FFFFFF"}]}}` → `state=="printing"`, `progress==0.41`, `layer==30`, `layers==123`, `remaining_s==540`, `nozzle==[218,220]`, `bed==[60,60]`, `error is None`, `active_slot==2`, `slots[0]=={"slot":1,"colour":"#FFFFFF","material":"PLA","has_filament":True}`.
  - `test_progress_percent_normalised`: `printProgress: 41` → `0.41`.
  - `test_remaining_estimated_when_missing`: no `estimatedTime`, `printDuration 600`, progress `0.5` → `remaining_s == 600`.
  - `test_state_names`: `pause→paused`, `cancel→cancelled`, `completed→completed`, `ready→ready`, `"weird"→unknown`.
  - `test_error_code`: `errorCode "E0103"` → `error == "E0103"`; `"0"` or `""` → `None`.
  - `test_missing_fields_left_out`: detail `{"status":"ready"}` → no `layers`, `remaining_s` or `file` keys.
  - `test_active_slot_hidden_before_layer_one`: printing, `printLayer 0`, `currentSlot 1` → `active_slot is None`.
  - `test_unreachable`: `read_status` with an `HttpClient` whose transport raises `httpx.ConnectError` → `reachable False`, `state "unknown"`, `reason` set; no exception.
  - `test_no_secrets`: `read_status` output JSON contains neither the fake serial nor the check code.
  - In `test_cli.py`, `test_build_records_colours_and_slots`: use the existing build test pattern with `--slots 1,3` and two colours; build.json `colours` and `mapping` as above. And `test_build_slots_count_must_match`: one `--slots` value for two filaments → exit 2.
- [ ] **Step 2:** `cd toolkit && uv run pytest tests/test_status.py tests/test_cli.py -q`. Expected: FAIL (module missing).
- [ ] **Step 3: Implement** `status.py` (state map as tested; `slots` via `print3d.ad5x.station.slots`; `checked_at` from `datetime.now().isoformat(timespec="seconds")` in `read_status`; no credentials → `unreachable(..., "no serial/check code configured")`). In `cli.py`, add `status` (no args) and `--slots` (comma list of 1–4) on `build`, passed into `build_all(..., slots=list[int] | None)`.
- [ ] **Step 4:** `uv run pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit:** `feat(toolkit): 3dp status, build records colours and slots`.

### Task 2: `3dp pane`: the pane state file

**Files:**
- Create: `toolkit/src/print3d/panestate.py`
- Modify: `toolkit/src/print3d/cli.py`
- Test: `toolkit/tests/test_panestate.py`

**Interfaces:**
- Produces: `STAGES: tuple[str, ...]`; `state_path() -> Path`; `read_state() -> dict | None`.
- Produces: `set_state(project: Path, *, stage: str | None = None, todo: dict | None = None, viewer_url: str | None = None, build: Path | None = None) -> dict`. It merges into the file; a different `project` starts from an empty state. `todo` is `{"who": "user"|"claude"|"none", "text": str, "reply": str | None}`. It always sets `project` (absolute path), `title` (the first `# ` heading of the project's `SPEC.md`, else the folder name), `views` (`<project>/preview/pane/views.json` if it exists, else null) and `updated_at` (ISO, seconds). It writes atomically (temp file plus rename).
- Produces: CLI `3dp pane where` → `{"path": …}`; `3dp pane show` → the state or `{}`; `3dp pane set --project D [--stage S] [--todo-user T [--todo-reply R] | --todo-claude T | --todo-none] [--viewer-url U] [--build B]` → the new state.

- [ ] **Step 1: Write failing tests** (with `monkeypatch.setenv("XDG_STATE_HOME", tmp)`):
  - `test_path_uses_xdg`: `state_path() == tmp/"3d-print"/"pane.json"`.
  - `test_set_then_merge`: set stage `size`, then set todo user "בחר גודל" → both kept; `updated_at` present.
  - `test_new_project_resets`: set stage `ready` on A, then set on B with no stage → `stage` absent.
  - `test_title_from_spec`: `SPEC.md` `# כובע המיון` → `title == "כובע המיון"`.
  - `test_bad_stage_rejected`: stage `"done"` → `BadInput`.
  - `test_views_found`: create `preview/pane/views.json` → `views` is its path.
  - `test_cli_where_and_set`: `main(["pane","set","--project",p,"--stage","ready","--todo-user","השב הדפס","--todo-reply","הדפס"])` exits 0 and the file holds `todo.reply == "הדפס"`; `main(["pane","where"])` prints the path.
- [ ] **Step 2:** `uv run pytest tests/test_panestate.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** as in Interfaces; the CLI uses a nested subparser `pane` with `set|show|where`.
- [ ] **Step 4:** `uv run pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit:** `feat(toolkit): 3dp pane state file`. In the same commit, change the spec's `3dp pane --where` to `3dp pane where`.

### Task 3: Pane views: shaded SVG pictures

**Files:**
- Create: `toolkit/src/print3d/paneviews.py`
- Modify: `toolkit/src/print3d/viewer.py:build_viewer` (call it; add `"pane_views"` to the result)
- Test: `toolkit/tests/test_paneviews.py`

**Interfaces:**
- Produces: `AZIMUTHS = tuple(range(0, 360, 45))`, `ELEVATION = 25`, `MAX_SVG_CHARS = 120_000`, `TRIANGLES = 2500`.
- Produces: `render_views(parts: list[tuple[str, str, np.ndarray, np.ndarray]], out_dir: Path, title: str, size_mm: list[float]) -> dict`. Each part is `(name, colour "#RRGGBB", vertices centred on the bed with z ≥ 0, faces)`. It writes `view-000.svg … view-315.svg`, `view-top.svg` and `views.json` `{"title", "size_mm", "parts": [{"name","colour"}], "views": {"000": "view-000.svg", …, "top": "view-top.svg"}}`, and returns `{"dir": str, "views": 9, "triangles": int}`.

Rendering (the part the signature leaves open):
- Simplify with `viewer.simplify`, sharing `TRIANGLES` across parts by face count.
- Orthographic camera from azimuth/elevation (top: elevation 90).
- Back-face culling, then painter's sort by centroid depth.
- Lambert shade `0.35 + 0.65·max(0, n·light)` with the light at the camera, raised 30°, quantized to 16 levels.
- Fill is the part colour times the shade.
- Consecutive triangles with the same fill merge into one `<path>`, so draw order stays correct.
- viewBox `0 0 800 800`, with integer coordinates.
- One scale for all views: `360 / bounding-sphere radius`.
- The bed outline (220 mm square at z=0) goes first, as a thin grey path.
- If any file exceeds `MAX_SVG_CHARS`, re-render all views with 0.7× the triangles.

- [ ] **Step 1: Write failing tests** using a small box mesh, and a 20,000-face sphere for the size test:
  - `test_writes_nine_views_and_index`: 9 `.svg` files; `views.json` lists them; `parts[0].colour` equals the input.
  - `test_size_limit`: sphere → every file `len(text) < MAX_SVG_CHARS`.
  - `test_same_viewbox`: all files contain `viewBox="0 0 800 800"`.
  - `test_shaded_colour`: a white box view contains a fill that isn't `#FFFFFF` (shading applied), and no fill outside the part's hue family (for a red part, every model fill has R ≥ G and R ≥ B).
  - `test_deterministic`: two runs give identical bytes.
  - `test_build_viewer_writes_pane_views`: `build_viewer` writes `out.parent/"pane"/"views.json"` and returns `pane_views`.
- [ ] **Step 2:** `uv run pytest tests/test_paneviews.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** as above.
- [ ] **Step 4:** `uv run pytest -q`. Expected: all pass. Then render a real STL from a project with `3dp preview` and check one SVG by eye (convert with `qlmanage -t -s 800 -o <scratch> <svg>` and Read the PNG).
- [ ] **Step 5: Commit:** `feat(toolkit): shaded pane views written with the viewer`.

### Task 4: Hooks module: pane, polling, band, toasts

**Files:**
- Create: `hooks/hooks.json` (`{ "modules": ["./register.tsx"] }`)
- Create: `hooks/register.tsx` (events, timers, polling)
- Create: `hooks/logic.ts` (pure helpers)
- Create: `hooks/draw.tsx` (pane, band and widget trees)
- Create: `types/index.d.ts` (state contract); `.claude-plugin/plugin.json` gains `"types": "./types/index.d.ts"`
- Test: `hooks/register.test.tsx`

**Interfaces:**
- Consumes: `3dp status`, `3dp pane where` (Tasks 1–2), `views.json` and its SVG files (Task 3), all run as `uv run --project ${$.plugin.root}/toolkit 3dp …`.
- Produces, in `types/index.d.ts`: types `PaneFile` (the Task 2 file), `PrinterStatus` (Task 1 outputs), `Views` (views.json), and `PluginState['3d-print']` = `{ pane: PaneFile | null; status: PrinterStatus | null; statusAt: number; viewKey: string; autoTurn: boolean; plateClear: boolean; mapping: number[]; sentFor: string | null }`.
- Produces, in `logic.ts`: `stageOf(pane: PaneFile | null, status: PrinterStatus | null): Stage`; `bandText(pane, status): string | undefined` (undefined unless printing or paused); `toastFor(prev: PrinterStatus | null, next: PrinterStatus): string | undefined`; `formatMinutes(s: number): string` (e.g. `"שעה ו-10 דק׳"`, `"9 דק׳"`); `endsAt(nowMs: number, remainingS: number): string` (`HH:MM`); `STAGES`, `STAGE_LABELS`.
- Produces: pane id `print`, command `print-pane`.

- [ ] **Step 1: Write failing tests** in `register.test.tsx` (pattern of the example `pane.test.tsx`; stub `process.run` per argv and `fs.read` per path):
  - `stage tracker highlights the stage`: pane stage `slice` → Text `חיתוך` is bold/accent; the others aren't.
  - `printing status from the printer wins`: pane stage `ready`, status `printing` → stage `הדפסה`, a Progress with `value 0.41`, and Text containing `שכבה 30/123`.
  - `unreachable printer`: status `reachable:false` → Text `המדפסת לא זמינה`.
  - `no views`: `views` null → Text `אין עדיין תמונה של המודל`.
  - `full 3D link`: `viewer_url` set → a Link with that href and label `תלת-ממד מלא`; absent → no Link.
  - `rotate`: pressing `◀` changes the drawn Svg source to the 315 view and turns `autoTurn` off.
  - `band only while printing`: AbovePrompt with status ready → engine's own (`next`); printing → Text matching `/41%/`.
  - `toast on change only`: status ready → printing gives one toast; printing → printing gives none.
  - `logic`: `formatMinutes(540) == "9 דק׳"`, `endsAt(Date.UTC-based fixture, 540)` gives the expected `HH:MM` in local time, `stageOf(null, null) == "idea"`.
- [ ] **Step 2:** `claude plugin test .`. Expected: FAIL (module missing).
- [ ] **Step 3: Implement.** `session.start`: register `print-pane`, run `3dp pane where`, start `$.clock.every(3000, pollPane)` and a status timer that re-arms itself at 10 s or 60 s by state (status is polled only while the pane is placed or a print runs). `pollPane` reads the file; when `project` or `stage` changes from the stored value, `$.ui.open({ id: 'print', title: 'הדפסה' })` without focus. The auto-turn timer advances `viewKey` every 2.5 s while `autoTurn`. Draw in this order: todo card, stage tracker, model (Svg + ◀ ▶ למעלה buttons + Link), slots (one Svg of four swatches plus Text labels, "ריק" when empty), status (Progress, layer, `עוד …`, `מסתיים ב-HH:MM`, temperatures, error in red), and an age line. `placement === 'widget'` draws only the todo card and the progress.
- [ ] **Step 4:** `claude plugin validate . && tsc -p . && claude plugin test .`. Expected: no errors, tests pass.
- [ ] **Step 5: Commit:** `feat(pane): print pane, band and toasts`.

### Task 5: Talking back: filament choice, Print, fix and todo replies

**Files:**
- Modify: `hooks/draw.tsx`, `hooks/register.tsx`, `hooks/logic.ts`
- Test: `hooks/register.test.tsx`

**Interfaces:**
- Consumes: `build.json` (`seconds`, `used_g`, `colours`, `mapping`) through `pane.build`.
- Produces: `printMessage(project: string, colours: string[], mapping: number[]): string` (exact format below); `fixMessage(error: string): string`.

Message copy (exact):
```
הדפס (מחלונית ההדפסה): צבע 1 (#FFFFFF) ← חריץ 1, צבע 2 (#C0392B) ← חריץ 3. המשטח ריק ונקי.
print-pane: {"action":"print","project":"<abs path>","mapping":[{"tool":0,"slot":1},{"tool":1,"slot":3}],"plate_clear":true}
```
```
תקן את השגיאה E0103 (מחלונית ההדפסה).
print-pane: {"action":"fix","error":"E0103"}
```

- [ ] **Step 1: Write failing tests:**
  - `ready card`: stage `ready` with build.json → Text with time and grams; one Select per colour, preselected from `mapping`; the options label slots as `חריץ 2 · PLA · #C0392B`, and an empty one as `… · ריק`.
  - `print needs the plate`: Print pressed with `plateClear` false → no `prompt.submit`, a toast `סמן קודם שהמשטח ריק ונקי`.
  - `print sends once`: toggle the plate, press Print → `prompt.submit` called once with `printMessage(...)`; pressing again sends nothing, and Text `נשלח ל-Claude` is shown; a new `updated_at` re-enables it.
  - `select changes mapping`: choosing slot 3 for colour 2 → the message has `{"tool":1,"slot":3}`.
  - `empty slot refused`: mapping onto a slot with `has_filament:false` → no submit, toast `חריץ 3 ריק`.
  - `fix button`: status error `E0103` → a button `תקן את זה` submits `fixMessage("E0103")`.
  - `todo reply`: todo `{who:"user", text:"הורד את ההדפסה מהמשטח", reply:"הורדתי את ההדפסה מהמשטח"}` → a button whose press submits the reply text.
- [ ] **Step 2:** `claude plugin test .`. Expected: the new tests FAIL.
- [ ] **Step 3: Implement.** Plate toggle: a Button `☐/☑ המשטח ריק ונקי`. Print: a `variant="primary"` Button `הדפס`. `sentFor` stores the `pane.updated_at` of the send.
- [ ] **Step 4:** `claude plugin validate . && tsc -p . && claude plugin test .`. Expected: pass.
- [ ] **Step 5: Commit:** `feat(pane): choose filaments and print through Claude`.

### Task 6: Skills, docs, install

**Files:**
- Modify: `skills/prep-print/SKILL.md`, `skills/prep-print/references/ready-to-print.md`, `skills/print-project/SKILL.md`, `skills/print-watch/SKILL.md`
- Modify: `docs/printing.md`, `CLAUDE.md`, `docs/superpowers/specs/2026-11-26-integration-learning-improvements.md` (R1 status line)

- [ ] **Step 1: prep-print.** Add a "Pane" ground rule: call `3dp pane set` at each point listed in the spec's section 3. Step 3c passes `--slots` (the Step 1 slots) to `build`. Step 4 accepts the pane's `print-pane:` print message as the OK, only from the 3d-print plugin and at the `ready` stage. If its mapping differs from build.json's, rebuild with those slots' colours and `--slots`, then go to Step 5 with no question. An empty slot or a different material: stop and give one line. Step 4: show the camera picture only when the printer has a camera. Step 5 ends with `3dp pane set --stage printing --todo-none`.
- [ ] **Step 2: print-project and print-watch.** print-project calls `3dp pane set --project … --stage <stage>` when starting or resuming. print-watch: on completed, `--stage feedback --todo-user "הורד את ההדפסה מהמשטח" --todo-reply "הורדתי את ההדפסה מהמשטח"`. On an error, a todo with the playbook's first hands-on step. A `print-pane:` fix message runs the matching playbook.
- [ ] **Step 3: Docs.** In `docs/printing.md`, a "The print pane" section (5–6 lines: what it shows, Print button, `/print-pane`). `CLAUDE.md`: the pane's Print press counts as the start OK; the pane never commands the printer. R1 status: built 2026-12-02, see the pane design.
- [ ] **Step 4: Verify.** `cd toolkit && uv run pytest -q`; `claude plugin validate .`; `claude plugin test .`. Expected: all pass.
- [ ] **Step 5: Commit** `feat(skills): drive the print pane from the skills`, then run `scripts/update-local-install.sh`.
