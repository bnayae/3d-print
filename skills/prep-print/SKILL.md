---
name: prep-print
description: This skill should be used when the user wants a model sliced, sent to or started on the FlashForge AD5X printer, e.g. "prepare for printing", "slice this", "print this", "send to printer", "start the print", "upload to the printer", "map colours to slots", or in Hebrew "הכן להדפסה", "תדפיס", "תדפיס את זה", "שלח למדפסת", "תחתוך את המודל", "תתחיל הדפסה". It builds the AD5X .gcode.3mf with the 3dp CLI, maps colours to IFS slots, asks the pre-print questions, uploads, runs preflight and feed tests, and starts the print after explicit confirmation.
---

# prep-print: from model to a started print

Take parts (STL) from a project folder to a print running on the AD5X with the right colours in the right slots. Follow the steps in order; skip a step only when its answer is already known.

## Ground rules

- **Answer in the user's language** (often Hebrew). Keep file names, commands and tool names unchanged.
- **Never ask what is already known.** Read `PROJECT.md`, `print/build.json`, the file itself (`3dp inspect`) and the printer (`ifs_slots`, `printer_status`) first; show what was found and ask only for confirmation.
- Mark the suggested answer "(recommended)". Give one sentence on why each step matters.
- Printer tools are the ad5x MCP tools (`printer_status`, `ifs_slots`, `list_files`, `file_tools`, `camera_snapshot`, `preflight`, `load_slot`, `upload`, `start_print`, `clear_plate`, ...). Read-only ones need no permission.

### The physical-action pattern (every routine or high-impact call)

1. **Recommend and explain:** what, why (one sentence), what will happen, how long, any risk.
2. **One clear OK** from the user. Routine actions may be batched under one OK ("feed-test slots 1–3"). High-impact actions (`upload`, `start_print`, `clear_plate`, `set_temperature`, `level`, `cancel`) need a summary first.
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

PLA is the default. Pre-fill from `PROJECT.md` and the slots (`ifs_slots` shows each slot's material) and confirm in one line: "Material: PLA, which is what is loaded (recommended)". If another material is wanted, it needs its own template first (see Step 4, setup).

## Step 2: parts → colours → slots

1. List the parts (STL files in `source/`; run `3dp inspect "<file>"` for size and parts when unsure) and the colour each part should have, from `PROJECT.md`.
2. Call `ifs_slots` and show the four slots as a small table (slot, material, colour, has filament).
3. Number filaments in order of first use: filament 1, 2, ... Each filament is one `--colour`. Propose **tool i → slot i+1** (filament 1 → slot 1), matching colours to what is already loaded where possible; if a colour sits in a different slot, propose that slot instead and say so.
4. If a needed colour is not loaded, ask the user to place that spool (hands-on) and later record it with `set_slot(slot, material, colour)` (routine).

## Step 3: test piece first?

When the model has a mechanism (hinge, snap fit, thread, press fit, moving parts), ask whether to print a small test piece of that feature first; it costs minutes and saves a failed big print. "(recommended)" for a first print of a mechanism. Otherwise skip the question.

## Step 4: build

```bash
uv run --project "${CLAUDE_PLUGIN_ROOT}/toolkit" 3dp build \
  --part "<project>/source/body.stl:Body:1" \
  --part "<project>/source/lid.stl:Lid:2" \
  --colour "#FFFFFF" --colour "#FF0000" \
  --material PLA \
  -o "<project>/print/<name>.3mf"
```

- `--part "<stl>:<name>:<filament>"` (filament is 1-based), one `--colour #RRGGBB` per filament in order.
- Optional: `--set key=value` for slicer overrides (e.g. `--set layer_height=0.12`), `--bed-centre X,Y` (default 110,110), `--title`.
- Output: `<name>.gcode.3mf` and `print/build.json` (`seconds`, `used_g`, `total_g`, `tool_count`, `mapping`). Report time and grams in plain words.
- Warning "Parts overlap the prime tower" → rebuild with `--bed-centre 100,100` (the prime tower is the small block that cleans the nozzle between colours).
- **Exit 3 with a setup hint** (no template): templates come from one file the user sliced once in their own OrcaSlicer app with the AD5X 0.4 nozzle profile. Explain that once, ask for that `.gcode.3mf` path, then run `3dp setup --from "<file.gcode.3mf>" --material PLA` and build again.

Record the parameters and output paths in `PROJECT.md`.

## Step 5: pre-print questions

Ask the questions in `references/preprint-questions.md` (plate clean, plate type, glue, home to watch the first layer, leveling). Ask them together in one message, each with its recommended answer pre-filled, skipping any already answered in this conversation or `PROJECT.md`.

## Step 6: upload (high-impact)

1. Check `printer_status`. If its state is completed or cancelled, the plate must be cleared first: take a `camera_snapshot`, show it, ask the user to confirm the plate is physically empty, then `clear_plate`.
2. Explain: "Upload copies `<name>.gcode.3mf` to the printer; it does not start printing." Get the OK, call `upload(local_path)` with the full `.gcode.3mf` path.
3. Verify with `list_files` that the file is there (the printer lists only the 10 newest files) and with `file_tools(file_name)` that `tool_count` equals the build's `tool_count`. A tool count of 0 means the printer did not read the colours; rebuild instead of printing.

## Step 7: preflight

Call `preflight(file_name, mappings)` with the mapping from Step 2, as a list of `{"tool": 0, "slot": 1}` objects (tool 0-based, slot 1-based; map **every** tool, including in a single-colour file). Show the table. Fix each ❌ by its "Fix" column before continuing.

## Step 8: feed test (routine, one batched OK)

`hasFilament` only sees filament at the IFS inlet, not whether it reaches the nozzle; "material run out" and E0103 feed timeouts have happened with it true. So before every multi-colour print, feed-test each needed slot:

1. Ask once: "I'll load slots 1, 2 and 3 one after another. Each heats the nozzle and pushes filament through, about 1–2 minutes per slot; the colour should come out of the nozzle. OK? (recommended)"
2. Call `load_slot(slot)` for each needed slot. Check `ok` and `error` in the result, then take a `camera_snapshot` and look for the right colour at the nozzle.
3. Report a short table: slot, colour, result. On a failure stop and use the recovery playbook in `print-watch` (`references/recovery.md`).

For a single-colour print, one load of the mapped slot is enough.

## Step 9: start (high-impact)

Show a summary, then wait for an explicit OK:

| | |
| --- | --- |
| File | `<name>.gcode.3mf` |
| Mapping | tool 0 (white) → slot 1, tool 1 (red) → slot 2 |
| Time / filament | about 2 h 10 min, 38 g |
| Options | leveling on, first-layer inspection off |

Then call `start_print(file_name, mappings, leveling, flow_calibration, first_layer_inspection)`. Pass the mapping always: without it the printer prints everything from slot 1. Use `leveling=true` for a first print on a new or freshly cleaned plate (the separate `level` tool is unverified on this firmware, so prefer this option).

Verify: `printer_status` shows printing, and a `camera_snapshot` after a few minutes shows the first layer. Report, update **Status** in `PROJECT.md`, and hand over to `print-watch` for monitoring.

## Additional resources

- **`references/preprint-questions.md`** — the pre-print questions, why each matters, recommended answers and how each answer changes the start options.
- **`../print-watch/references/recovery.md`** — what to do when a load, upload or start fails.
