# Pre-print questions

Ask these after the build and before the upload, in **one message**, translated into the user's language. Pre-fill every answer that is already known (this conversation, `PROJECT.md` Decisions, earlier prints in `log.md`) and only ask for confirmation of those. Each question gets one sentence on why it matters and a "(recommended)" answer.

Record the answers under **Decisions** in `PROJECT.md` so the next print does not ask again (plate type and glue rarely change).

## 1. Is the build plate clean and empty?

- **Why:** a leftover print or a fingerprint (skin oil) is the most common reason the first layer does not stick.
- **Recommended:** "Yes, I removed the last print and wiped the plate" (if it was not wiped recently: wash with warm water and dish soap, or wipe with isopropyl alcohol, and do not touch the print area afterwards).
- **Claude's part:** take a `camera_snapshot` and show it. If `printer_status` shows a completed or cancelled job, the plate must also be marked cleared with `clear_plate` (high-impact): the user confirms the plate is physically empty, looking at the snapshot, before Claude calls it.

## 2. Which plate is on the printer?

- **Why:** some plate surfaces need glue for PLA and others do not, and the wrong assumption makes prints either fall off or stick too hard.
- **Options:** the plate that came with the printer (recommended default if unknown; ask the user whether its surface feels textured or smooth), a textured PEI plate, a smooth PEI plate, or another plate.
- Ask once and remember it in `PROJECT.md`.

## 3. Glue stick?

- **Why:** glue helps small or tall-narrow parts stay on the plate; on textured PEI with PLA it is usually not needed.
- **Recommended:** textured PEI + PLA → "no glue (recommended)". Smooth plate, very small contact area, or a print that failed to stick before → "thin layer of glue stick (recommended)".

## 4. Will you be home to watch the first layer?

- **Why:** most failures show up in the first 10–15 minutes; catching them early saves filament and time.
- **Recommended:** "Yes, I'll be around for the first 15 minutes (recommended)". Claude takes a `camera_snapshot` after the first layer and reports what it sees.
- If no (overnight or away): suggest starting when they are home, or accept and plan a check later via `print-watch`. For long prints, mention that pausing overnight and resuming is possible but can leave a visible line (see `recovery.md` in print-watch).
- Optional, for a valuable or long print: `first_layer_inspection=true` lets the printer check the first layer itself.

## 5. Level the bed before this print?

- **Why:** leveling before a first print on a new plate (or after the plate was removed or the printer moved) prevents the first layer from failing.
- **Recommended:** "yes" for the first print on this plate or after moving the printer; otherwise "no (recommended)" to save a few minutes.
- **How:** pass `leveling=true` to `start_print`; it runs automatically before printing. Prefer this to the separate `level` tool, which is unverified on firmware 3.1.8.

## How answers map to start options

| Answer | `start_print` option |
| --- | --- |
| Level: yes | `leveling=true` |
| Level: no | `leveling=false` |
| Away, valuable print | `first_layer_inspection=true` |
| New material or brand | `flow_calibration=true` (adds a few minutes; recommended only then) |

Show the chosen options in the Step 9 summary of prep-print.
