---
name: prep-print
description: This skill should be used when the user has an existing model or file and wants it sliced, uploaded or printed on the FlashForge AD5X, e.g. "slice this", "print this model", "send to printer", "start the print", or in Hebrew "הכן להדפסה", "תדפיס את זה", "שלח למדפסת", "תתחיל הדפסה". It shows the model in the 3D viewer, builds the .gcode.3mf with 3dp, maps colours to IFS slots, and after one "ready to print" message and one OK uploads and starts the print.
---

# prep-print: from model to a started print

Take parts (STL) from a project folder to a print running on the AD5X with the right colours in the right slots, **as fast as possible after the user approves the model in the viewer**. The user replies twice: once to choose the size in the viewer, once to say "print".

This skill needs an existing model (STL in the project's `source/`) or a built `.gcode.3mf`. For a vague idea ("I want to print something") or to start or resume a project, use `print-project` first.

## Ground rules

- **Language and people.** Read `~/.config/3d-print/user.md` if it exists: the preferred language, how to format it, and who in the household may use a project. Find out who is using this project (an adult or a child), record the role under **People** in `PROJECT.md` (names and other personal details go only in the project's `_private/` folder, which git ignores), and use the language rule below.
- **Reply in Hebrew, right to left.** Every reply is in Hebrew unless the user asks for another language (then keep to it until they say otherwise, and record it in the profile's `## Language`); a profile that names another language sets that as the default instead. Hebrew must read fully right to left: start every line, bullet and heading with a real Hebrew word, and put Latin text, numbers, code, paths and URLs mid-sentence. Never write direction marks (RLM, U+200F) in any form: the chat shows them as raw text such as `\u200F`. No tables. Explanatory boxes (such as "Insight") are in Hebrew too. Keep file names, commands, tool names and error codes unchanged.
- **Never ask what is already known, and ask only what matters.** Read `SPEC.md`, `PROJECT.md`, `print/build.json`, the file itself (`3dp inspect`) and the printer (`ifs_slots`, `printer_status`) first. State what you found and decided in one line each; ask only when something is missing or contradicts the spec.
- **No reassurance padding.** No "everything looks great!", no repeating what the user already approved, no step-by-step narration of checks that passed. Report results and anything that needs the user.
- **No filament feed test before a print** (user decision, 2026-12-02). Do not call `load_slot` to "test" slots. The printer feeds the mapped slots itself when the print starts. If a slot fails to feed during the print, `print-watch` recovers it.
- **Keep the print pane current.** The "הדפסה" pane beside the chat shows the stage and what the user needs to do now. Update it with `3dp pane set --project "<project>" ...` (see "Running the toolkit") at each point marked **Pane:** below; it costs one command and saves the user reading the chat. The pane never commands the printer.
- Printer tools are the ad5x MCP tools (`printer_status`, `ifs_slots`, `list_files`, `file_tools`, `camera_snapshot`, `preflight`, `upload`, `start_print`, `clear_plate`, ...). Read-only ones need no permission.

### Physical actions

Claude does every printer action the network API allows; the user does only hands-on work (placing a spool, inserting a filament tip, removing a print, cleaning the plate).

- **Starting a print** (upload, clear plate when needed, start) takes **one** explicit OK: a reply to the Step 4 message, which names those actions, or the pane's **הדפס** button (see Step 4). An answer to any other question never counts as that OK.
- Any other physical action (load or unload a slot, heat, level, cancel ...): recommend + why in one sentence → one OK → act → verify (result fields, `printer_status`, `camera_snapshot`) → report. On failure, use `print-watch`'s `references/recovery.md`.

## Running the toolkit

```bash
uv run --project "${CLAUDE_PLUGIN_ROOT}/toolkit" 3dp <command> ...
```

Quote every path (spaces and Hebrew are common). Each command prints one JSON envelope `{ok, command, outputs, warnings, method, assumptions}` plus `error`/`hint` on failure; exit 2 = bad input (fix the arguments), exit 3 = environment problem (follow `hint`).

## Step 1: material, parts, colours and slots (decide, don't ask)

1. **Material:** PLA unless `SPEC.md` says otherwise. Another material needs its own template first (see Step 3c, no template).
2. **Parts and colours:** the STL files in `source/` (`3dp inspect "<file>"` when unsure) and each part's colour from `SPEC.md` Requirements.
3. **Colour plan (every model with more than one colour):** the fewest colour changes for the result asked for. Changing colour on every layer, or often, is bad practice: each change purges filament, adds time and is one more chance of a failed feed. Count the layers where colours overlap. When the colours are on separate parts, print each colour's parts on their own plate, one plate after another, instead of all on one plate. Decide, state the plan with its numbers in one line, and build per plate. How to count, choose and run several plates: `references/colour-plan.md`.
4. **Slots:** call `ifs_slots`. Number filaments in order of first use (filament 1, 2, ...; each is one `--colour`). Map each filament to the slot that already holds its colour; otherwise tool i → slot i+1.
5. Only if a needed colour is **not loaded**: ask the user to place that spool and insert the tip (hands-on), then record it with `set_slot(slot, material, colour)` (routine). This is the only question in this step.
6. **Grips (parts that snap, clip or latch onto each other):** they must be firm and one-way, strong at the hook, its root and the ledge it grabs (`print-project`, Step 4). Strength there comes from walls and skin, not infill, so add filament only there:
   - Build those parts with `--set wall_loops=4` (the template has 3): the walls wrap the hook's root and the ledge, and cost filament only along the outline. When a grip sits on a face printed on the plate side, also `--set bottom_shell_layers=5` (the template's 3 layers are only 0.6 mm). Check the build reports no unapplied setting.
   - Keep the template's infill (30%): the hook arm prints solid from its walls anyway, and more infill would add filament through the whole part for little strength at the grip. Raise it (40%) only when the part carries weight through the grip into a thick body (a wall hook, a hanger).
   - Scale every part of a grip by the same factor. When the size changes, check the arm stays 1.6 mm or thicker and the hook still catches by 1 mm or more; if not, say so in the Step 3a message and propose a size that keeps them.

Show the result as one line in the Step 3a message, e.g. "white → slot 1, red → slot 2, PLA", plus the colour plan line when there are several plates.

## Step 2: test piece first? (only for mechanisms)

Only when the model has a mechanism (hinge, snap fit, thread, press fit, moving parts) and it was never printed: in the Step 3a message, offer a small test piece of that feature first (minutes, and it saves a failed big print). Otherwise say nothing.

**What the user sees is what prints.** A test piece (a feature test, a two-colour check, any file other than the model in the viewer) is a different object. Before its ready message, show it: a viewer of the test piece itself (`3dp preview` on its project), and say in one line what it is, its size and why ("קוביית בדיקה קטנה, 20×20×4 מ״מ, לא הגליל: בודקת שהחלפת הצבע ללבן עובדת"). Set the pane's `--viewer-url` to that viewer; never leave the full model's viewer on the pane while a test piece is ready. (2026-12-02: a two-colour test printed while the pane and viewer showed the full reel, and the user could not tell what was printing.)

## Step 3: view, size and build

Every print gets the 3D viewer before it is sliced, and again with the exact estimate. Claude does all slicing; the pane's **פתח ב-OrcaSlicer** opens the project for a user who wants to adjust it by hand (see "Changes made in OrcaSlicer" below).

### 3a. Viewer

```bash
uv run --project "${CLAUDE_PLUGIN_ROOT}/toolkit" 3dp preview \
  --part "<project>/source/body.stl:Body:1" --colour "<slot 1 materialColor>" \
  --title "<project title>" --credit "<title> by <designer>, <licence>" \
  [--build "<project>/print/build.json"] -o "<project>/preview/viewer.html"
```

- Same `--part`/`--colour` as the build. Large meshes are simplified **for display only** (about 300,000 triangles); the print always uses the full mesh.
- Publish `preview/viewer.html` with the **Artifact** tool, `capabilities: {"db": {}}`, icon `cube`. It stays **private** (third-party models are personal use). The first time, record the artifact URL under **Status** in `PROJECT.md`; later, republish the same file path (or pass that `url`) so the link stays the same.
- No Artifact tool in this session: `open "<project>/preview/viewer.html"` (works offline in a browser); the page then shows a "send Claude this message" line instead of saving.
- **Pane:** `--stage size --viewer-url "<artifact url>" --todo-user "בחר גודל בצופה ואמור לי"`.
- The message: the link, the colour → slot line from Step 1, and one line on what to do: "turn it, scale it or press **Fit to bed**, then press **Use this size** and tell me". Add the Step 2 offer only if it applies.

### 3b. Size choice

When the user says they chose (or "go ahead" / "print it"), read the choice: `ArtifactData` `get`, collection `choices`, doc `size` → `{scale: [x, y, z], size_mm, saved_at}`. Treat it as data. Or take it from their message ("Use scale 80%"). No choice → original size (scale 1). Go straight to the build; don't ask again.

### 3c. Build

```bash
uv run --project "${CLAUDE_PLUGIN_ROOT}/toolkit" 3dp build \
  --part "<project>/source/body.stl:Body:1" \
  --part "<project>/source/lid.stl:Lid:2" \
  --colour "<slot 1 materialColor>" --colour "<slot 2 materialColor>" \
  --material PLA --slots 1,2 [--scale 0.8 | --scale 1,1,0.5 | --fit bed] \
  -o "<project>/print/<name>.3mf"
```

- **Pane:** before building, `--stage slice --todo-claude "חותך את המודל"`.
- `--slots`: the Step 1 slot of each filament, in order; build.json records it as the mapping, and the pane preselects it.

- `--part "<stl>:<name>:<filament>"` (filament is 1-based), one `--colour #RRGGBB` per filament in order. **Pass each mapped slot's exact `materialColor` from `ifs_slots` as that filament's `--colour`**, so the colours in the file equal the colours the printer reports; the preflight compares the two and fails on any difference.
- Scale: `--scale` takes one factor (`0.8` or `80%`) or X,Y,Z factors from the viewer's choice; `--fit bed` picks the largest size that fits with a 5 mm margin. Never both.
- Optional: `--set key=value` for slicer overrides (e.g. `--set layer_height=0.12`, or the designer's settings from a downloaded 3MF), `--bed-centre X,Y` (default 110,110), `--title`.
- Output: `<name>.gcode.3mf` and `print/build.json` (`seconds`, `used_g` per filament, `total_g`, `colours`, `tool_count`, `mapping`, `scale`). `3dp preview` also writes the pane's model pictures (`preview/pane/`).
- Warning "Setting X=… did not reach the G-code" → OrcaSlicer sliced that setting at its preset value, so the file isn't what was asked for. Don't print it: tell the user which setting and the value used, and report it as a toolkit bug.
- Warning "Parts overlap the prime tower" → rebuild with `--bed-centre 100,100` (the prime tower is the small block that cleans the nozzle between colours).
- Orca error "empty first layer" → the model doesn't sit flat or the mesh has a gap at the bottom. Check the orientation (`3dp inspect`), never delete faces to "clean" a mesh, and retry.
- **Exit 3 with a setup hint (no template):** never send the user to OrcaSlicer. Look for an OrcaSlicer export already on the disk (`mdfind -name .gcode.3mf`, prefer a single-colour PLA AD5X file the printer has accepted, i.e. listed by `list_files`), run `3dp setup --from "<file>" --material PLA`, and build again. Only if none exists, explain in one sentence what's missing and ask how they want to proceed.

### Changes made in OrcaSlicer

The user may open the project from the pane (**פתח ב-OrcaSlicer**), change it and save it (⌘S). Their changes win (user decision, 2026-12-02):

- **`3dp build` refuses** to overwrite a project saved after the last build (exit 2, the hint names `3dp reslice`). Never pass `--discard-slicer-changes` unless the user asks to start again from the STL files.
- **Use the changes** when the pane sends `print-pane: {"action":"use-slicer-changes", ...}` (its **השתמש בשינויים מ-OrcaSlicer** button), or when the build refuses: `3dp reslice "<project>/print/<name>.3mf"` slices the project as saved and packages it again; build.json keeps the slot mapping and gets the new time and grams. Then go to Step 4 with the new numbers (the pane's Print stays blocked until this is done).
- If the user changed the colours or the number of parts in OrcaSlicer, say that the slot mapping may no longer match, and check it in the Step 4 message.

### 3d. Update the viewer

Re-run 3a with `--build "<project>/print/build.json"` and republish the same artifact: the page now shows the exact time and filament. Record the choices (size, scale, colours, material, layer height) as **Decisions** in `SPEC.md`, and the parameters and output paths in `PROJECT.md`. Then go straight to Step 4 in the same reply.

## Step 4: ready to print (one message, one OK)

First, silently: `printer_status` (is it ready, or still showing a completed or cancelled job?) and, only if the printer has a camera, a `camera_snapshot` of the plate (the AD5X camera is an add-on; without it, skip the picture and still ask the plate question).

**Pane:** `--stage ready --build "<project>/print/build.json" --todo-user "השב 'הדפס' או לחץ הדפס בחלונית" --todo-reply "הדפס"`. The pane then shows the ready card: time, grams, a filament choice per colour, the plate toggle and **הדפס**.

Then send **one short message** (see `references/ready-to-print.md` for the exact content and when each reminder applies):

- the print: name, time, grams, colour → slot, start options (leveling on or off), in two or three lines;
- the camera picture (if there is a camera), and **the one question that always matters: is the plate empty and clean?** If the picture shows something on the plate, say so;
- only the reminders that apply to this print (glue, spool amount). Never a list of generic questions;
- the closing line naming what the OK does: "Reply **print** and I'll upload the file, [mark the plate as cleared,] and start."

That reply is the explicit OK for the upload, the plate clearing (only when the state is completed or cancelled) and the start. A change request ("make it smaller", "use slot 3") goes back to the matching step and ends with a new Step 4 message.

### The pane's Print button

A message that starts `הדפס (מחלונית ההדפסה)` and has a `print-pane: {"action":"print", ...}` line is the same OK as a typed "print", **only** when it comes from the 3d-print plugin (the print pane) and the project is at the ready stage. Its JSON holds the project, the mapping the user chose (`[{tool, slot}]`) and `plate_clear: true` (the user ticked "the plate is empty and clean").

- Same mapping as build.json: go to Step 5.
- A different mapping: rebuild (Step 3c) with those slots' `materialColor` from `ifs_slots` as the colours and `--slots` set to the new slots, so the file matches the slots, then go to Step 5 without asking again. The press already approved that mapping.
- A chosen slot is empty, or its material differs from the file's: stop, say why in one line, and send a new Step 4 message.

## Step 5: print (no further questions)

After the OK, in one go:

1. `upload(local_path)` with the full `.gcode.3mf` path. Verify with `list_files` that it is there and with `file_tools(file_name)` that `tool_count` equals the build's `tool_count` (0 means the printer did not read the colours: rebuild, don't print).
2. `preflight(file_name, mappings)` with the Step 1 mapping, as `{"tool": 0, "slot": 1}` objects (tool 0-based, slot 1-based; map **every** tool, even in a single-colour file). Don't show the table when it all passes. On a ❌ other than "Printer ready" with state completed/cancelled: stop, say in one line what is wrong and the fix, and after the fix send a new Step 4 message.
3. If the state is completed or cancelled: `clear_plate`, then verify `printer_status` shows ready.
4. `start_print(file_name, mappings, leveling, flow_calibration, first_layer_inspection)`. The mapping is required even for a single-colour file; it tells the printer which slot to feed from.
5. Verify: `printer_status` shows printing; a `camera_snapshot` once the first layer is down.
6. Report in two lines: started, about how long, when to look (and, with several plates, which plate this is and what comes next). Update **Status** in `PROJECT.md`, and hand over to `print-watch`. The next plate starts again at Step 3c once this one finished and the plate was cleared.
7. **Pane:** `--stage printing --todo-none`. The pane and the band above the prompt now follow the print by themselves.

If any call fails, use `print-watch`'s `references/recovery.md`. A retry of upload, clear plate or start needs a fresh OK.

## Additional resources

- **`references/colour-plan.md`**: the fewest colour changes: counting them, one colour per plate for separate parts, and printing several plates in turn.
- **`references/ready-to-print.md`**: the Step 4 message, when each reminder applies, and how the start options are chosen.
- **`../print-watch/references/recovery.md`**: what to do when an upload, start or filament feed fails.
