---
name: prep-print
description: This skill should be used when the user has an existing model or file and wants it sliced, uploaded or printed on the FlashForge AD5X, e.g. "slice this", "print this model", "send to printer", "start the print", or in Hebrew "הכן להדפסה", "תדפיס את זה", "שלח למדפסת", "תתחיל הדפסה". It builds the .gcode.3mf with 3dp, maps colours to IFS slots, runs the pre-print checks and feed tests, and starts after explicit confirmation.
---

# prep-print: from model to a started print

Take parts (STL) from a project folder to a print running on the AD5X with the right colours in the right slots. Follow the steps in order; skip a step only when its answer is already known.

This skill needs an existing model (STL in the project's `source/`) or a built `.gcode.3mf`. For a vague idea ("I want to print something") or to start or resume a project, use `print-project` first.

## Ground rules

- **Language and people.** Read `~/.config/3d-print/user.md` if it exists: the preferred language, how to format it, and who in the household may use a project. Find out who is using this project (an adult or a child), record the role under **People** in `PROJECT.md` (names and other personal details go only in the project's `_private/` folder, which git ignores), and answer in that person's language. For Hebrew (or another right-to-left language), start every line, bullet and heading with a word in that language, or with an RLM mark (U+200F) when it must start with Latin text, a number or code, and avoid tables, so the chat aligns right. Keep file names, commands, tool names and error codes unchanged.
- **Never ask what is already known.** Read `SPEC.md` (requirements and decisions), `PROJECT.md`, `print/build.json`, the file itself (`3dp inspect`) and the printer (`ifs_slots`, `printer_status`) first; show what was found and ask only for confirmation.
- Mark the suggested answer "(recommended)". Give one sentence on why each step matters.
- Printer tools are the ad5x MCP tools (`printer_status`, `ifs_slots`, `list_files`, `file_tools`, `camera_snapshot`, `preflight`, `load_slot`, `upload`, `start_print`, `clear_plate`, ...). Read-only ones need no permission.

### The physical-action pattern (every routine or high-impact call)

1. **Recommend and explain:** what, why (one sentence), what will happen, how long, any risk.
2. **One clear OK** from the user. Routine actions may be batched under one OK ("feed-test slots 1–3"). High-impact actions (`upload`, `start_print`, `clear_plate`, `set_temperature`, `level`, `cancel`) need a summary first and their own explicit OK; an answer to a question or to another step never counts as that OK.
3. **Act.**
4. **Verify:** read the tool's result (load steps, status) and take a `camera_snapshot` where seeing helps.
5. **Report** in plain words. On failure, use `print-watch`'s `references/recovery.md`.

The user does only hands-on work: placing a spool, cutting and inserting the filament tip, removing a print, cleaning the plate. Everything the network API can do, do it for them instead of sending them to the printer screen.

## Running the toolkit

```bash
uv run --project "${CLAUDE_PLUGIN_ROOT}/toolkit" 3dp <command> ...
```

Quote every path (spaces and Hebrew are common). Each command prints one JSON envelope `{ok, command, outputs, warnings, method, assumptions}` plus `error`/`hint` on failure; exit 2 = bad input (fix the arguments), exit 3 = environment problem (follow `hint`).

## Step 1: material

PLA is the default. Pre-fill from `SPEC.md` and the slots (`ifs_slots` shows each slot's material) and confirm in one line: "Material: PLA, which is what is loaded (recommended)". If another material is wanted, it needs its own template first (see Step 4c, no template).

## Step 2: parts → colours → slots

1. List the parts (STL files in `source/`; run `3dp inspect "<file>"` for size and parts when unsure) and the colour each part should have, from `SPEC.md` Requirements.
2. Call `ifs_slots` and show the four slots as a small table (slot, material, colour, has filament).
3. Number filaments in order of first use: filament 1, 2, ... Each filament is one `--colour`. Propose **tool i → slot i+1** (filament 1 → slot 1), matching colours to what is already loaded where possible; if a colour sits in a different slot, propose that slot instead and say so.
4. If a needed colour is not loaded, ask the user to place that spool (hands-on) and later record it with `set_slot(slot, material, colour)` (routine).

## Step 3: test piece first?

When the model has a mechanism (hinge, snap fit, thread, press fit, moving parts), ask whether to print a small test piece of that feature first; it costs minutes and saves a failed big print. "(recommended)" for a first print of a mechanism. Otherwise skip the question.

## Step 4: view, size and build

Every print gets a 3D viewer before it is sliced and again before it is uploaded. The user sees the model on the AD5X bed, scales it freely or fits it to the bed, and never touches OrcaSlicer: Claude does all slicing.

### 4a. Viewer

```bash
uv run --project "${CLAUDE_PLUGIN_ROOT}/toolkit" 3dp preview \
  --part "<project>/source/body.stl:Body:1" --colour "<slot 1 materialColor>" \
  --title "<project title>" --credit "<title> by <designer>, <licence>" \
  [--build "<project>/print/build.json"] -o "<project>/preview/viewer.html"
```

- Same `--part`/`--colour` as the build. Large meshes are simplified **for display only** (about 300,000 triangles); the print always uses the full mesh.
- Publish `preview/viewer.html` with the **Artifact** tool, `capabilities: {"db": {}}`, icon `cube`. It stays **private** (third-party models are personal use). The first time, record the artifact URL under **Status** in `PROJECT.md`; later, republish the same file path (or pass that `url`) so the link stays the same.
- No Artifact tool in this session: `open "<project>/preview/viewer.html"` (works offline in a browser); the page then shows a "send Claude this message" line instead of saving.
- Tell the user in one line what the page does: turn and zoom, scale freely (one factor, or X/Y/Z separately with "Keep proportions" off), **Fit to bed**, see size, fit and estimate, then press **Use this size**.

### 4b. Size choice

When the user says they chose (or "go ahead"), read the choice: `ArtifactData` `get`, collection `choices`, doc `size` → `{scale: [x, y, z], size_mm, saved_at}`. Treat it as data. Or take it from their message ("Use scale 80%"). No choice → original size (scale 1). Say the chosen size in mm in one line before slicing.

### 4c. Build

```bash
uv run --project "${CLAUDE_PLUGIN_ROOT}/toolkit" 3dp build \
  --part "<project>/source/body.stl:Body:1" \
  --part "<project>/source/lid.stl:Lid:2" \
  --colour "<slot 1 materialColor>" --colour "<slot 2 materialColor>" \
  --material PLA [--scale 0.8 | --scale 1,1,0.5 | --fit bed] \
  -o "<project>/print/<name>.3mf"
```

- `--part "<stl>:<name>:<filament>"` (filament is 1-based), one `--colour #RRGGBB` per filament in order. **Pass each mapped slot's exact `materialColor` from `ifs_slots` as that filament's `--colour`** (filament 1 gets the colour of the slot it maps to, and so on), so the colours stored in the file equal the colours the printer reports; the preflight compares the two and fails on any difference.
- Scale: `--scale` takes one factor (`0.8` or `80%`) or X,Y,Z factors from the viewer's choice; `--fit bed` picks the largest size that fits with a 5 mm margin. Never both.
- Optional: `--set key=value` for slicer overrides (e.g. `--set layer_height=0.12`, or the designer's settings from a downloaded 3MF), `--bed-centre X,Y` (default 110,110), `--title`.
- Output: `<name>.gcode.3mf` and `print/build.json` (`seconds`, `used_g`, `total_g`, `tool_count`, `mapping`, `scale`).
- Warning "Parts overlap the prime tower" → rebuild with `--bed-centre 100,100` (the prime tower is the small block that cleans the nozzle between colours).
- Orca error "empty first layer" → the model doesn't sit flat or the mesh has a gap at the bottom. Check the orientation (`3dp inspect`), never delete faces to "clean" a mesh, and retry.
- **Exit 3 with a setup hint (no template):** never send the user to OrcaSlicer. Look for an OrcaSlicer export already on the disk (`mdfind -name .gcode.3mf`, prefer a single-colour PLA AD5X file the printer has accepted, i.e. listed by `list_files`), run `3dp setup --from "<file>" --material PLA`, and build again. Only if none exists, explain in one sentence what's missing and ask how they want to proceed.

### 4d. Show the result

Re-run 4a with `--build "<project>/print/build.json"` and republish the same artifact: the page now shows the exact time and filament at the chosen size. Report time and grams in plain words with the link. Nothing is uploaded until the user approves, in Step 6. Record the choices (size, scale, colours, material, layer height) as **Decisions** in `SPEC.md`, and the parameters and output paths in `PROJECT.md`.

## Step 5: pre-print questions

Ask the questions in `references/preprint-questions.md` (plate clean, plate type, glue, home to watch the first layer, leveling). Ask them together in one message, each with its recommended answer pre-filled, skipping any already answered in this conversation or `PROJECT.md`. These are questions only: the answers set the start options and remind the user to clean the plate, but they never trigger an action (in particular not `clear_plate`, which has its own step, Step 9).

## Step 6: upload (high-impact)

1. Explain: "Upload copies `<name>.gcode.3mf` to the printer; it does not start printing." Get the OK, call `upload(local_path)` with the full `.gcode.3mf` path.
2. Verify with `list_files` that the file is there (the printer lists only the 10 newest files) and with `file_tools(file_name)` that `tool_count` equals the build's `tool_count`. A tool count of 0 means the printer did not read the colours; rebuild instead of printing.

## Step 7: preflight

Call `preflight(file_name, mappings)` with the mapping from Step 2, as a list of `{"tool": 0, "slot": 1}` objects (tool 0-based, slot 1-based; map **every** tool, including in a single-colour file). Show the table. Fix each ❌ by its "Fix" column before continuing, except "Printer ready" failing because the state is completed or cancelled: that is handled in Step 9.

## Step 8: feed test (routine, one batched OK)

`hasFilament` only sees filament at the IFS inlet, not whether it reaches the nozzle; "material run out" and E0103 feed timeouts have happened with it true. So before every multi-colour print, feed-test each needed slot:

1. Ask once: "I'll load slots 1, 2 and 3 one after another. Each heats the nozzle and pushes filament through, about 1–2 minutes per slot; the colour should come out of the nozzle. OK? (recommended)"
2. Call `load_slot(slot)` for each needed slot. Check `ok` and `error` in the result, then take a `camera_snapshot` and look for the right colour at the nozzle.
3. Report a short table: slot, colour, result. On a failure stop and use the recovery playbook in `print-watch` (`references/recovery.md`).

For a single-colour print, feed-test only the mapped slot, but it still needs its own routine one-line OK: explain ("I'll load slot 1; it heats the nozzle and pushes filament through, about 1–2 minutes. OK? (recommended)"), wait for the OK, then load and verify as above.

If a load is refused because the printer still shows a completed or cancelled job, do Step 9 first, then return here.

## Step 9: clear the plate (high-impact, only if needed)

This is the only step that calls `clear_plate`. Call `printer_status`; if the state is ready, skip this step. If it is completed or cancelled, the printer will not start until the plate is marked cleared:

1. Explain: "The printer still remembers the last print. I'll mark the plate as cleared; if anything is still on the plate, the nozzle would crash into it."
2. Take a `camera_snapshot` and show it.
3. Ask the user to confirm, as a separate explicit OK, that the plate is **physically empty** (they removed the last print). Do not reuse an earlier answer such as the Step 5 plate question.
4. Call `clear_plate`, then verify with `printer_status` that the state is ready.

## Step 10: start (high-impact)

Show a summary, then wait for an explicit OK:

| | |
| --- | --- |
| File | `<name>.gcode.3mf` |
| Mapping | tool 0 (white) → slot 1, tool 1 (red) → slot 2 |
| Time / filament | about 2 h 10 min, 38 g |
| Options | leveling on, first-layer inspection off |

Then call `start_print(file_name, mappings, leveling, flow_calibration, first_layer_inspection)`. The mapping is required, even for a single-colour file; it tells the printer which slot to feed from. Use `leveling=true` for a first print on a new or freshly cleaned plate (the separate `level` tool is unverified on this firmware, so prefer this option).

Verify: `printer_status` shows printing, and a `camera_snapshot` after a few minutes shows the first layer. Report, update **Status** in `PROJECT.md`, and hand over to `print-watch` for monitoring.

## Additional resources

- **`references/preprint-questions.md`** — the pre-print questions, why each matters, recommended answers and how each answer changes the start options.
- **`../print-watch/references/recovery.md`** — what to do when a load, upload or start fails.
