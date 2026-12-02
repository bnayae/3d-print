# The "ready to print" message

prep-print Step 4 sends **one** short message after the build, in the user's language. It replaces the old pre-print question list and the filament feed test (removed at the user's request on 2026-12-02: too many questions and reassurances before every print). Its job: show what will be printed, ask the one thing Claude cannot check remotely, remind only what applies to *this* print, and get one OK.

## Content, in this order

1. **The print, in 2–3 lines:** name, time and the clock time it ends ("about 2 h 10 min, done around 18:40"), grams, colour → slot ("white → slot 1, red → slot 2"), and the start options in plain words ("leveling: off").
2. **The plate:** the `camera_snapshot` (only when the printer has a camera; this AD5X has none) and one question: "Is the plate empty and clean?" If the picture shows a part or debris, say what you see.
3. **Reminders, only when they apply** (zero is normal):
   - **Glue:** when the part touches the plate with a small area (footprint under about 20 × 20 mm), is tall and narrow (height over 3× the smallest base side), or an earlier print of this project came loose (`log.md`). "Add a thin layer of glue stick where the part sits."
   - **Spool amount:** when one filament needs more than 100 g (`used_g` in `build.json`), or that slot ran out before (`log.md`). "Slot 2 (red) needs about 140 g; check the spool isn't nearly empty." The printer cannot see how much is left on a spool.
   - **A long print:** more than 6 hours, one line on when it ends. No question about being home.
4. **The OK line, naming what it does:** "Reply **print** and I'll upload the file, mark the plate as cleared, and start." Leave out "mark the plate as cleared" when `printer_status` is already ready.

Never add: questions with an obvious answer, a list of things that passed, "everything looks good", or a second confirmation after the user said "print".

## Start options (Claude decides, states them in line 1)

| Option | Default | On when |
| --- | --- | --- |
| `leveling` | off | the user says the printer was moved or the plate was changed, the last print came loose, or there is no earlier print in any project's `log.md` |
| `flow_calibration` | off | a new material or brand was just loaded (`set_slot` changed the material) |
| `first_layer_inspection` | off | the user asks for it |

The user can change any of them in their reply ("print, with leveling"); that still counts as the OK.

## Example (English; send it in the user's language)

> Ready: sorting hat, 2 h 10 min (done around 18:40), 38 g. White → slot 1, red → slot 2. Leveling off.
> [camera picture] Is the plate empty and clean?
> The brim of the hat is thin: add a thin layer of glue stick where it sits.
> Reply **print** and I'll upload the file, mark the plate as cleared, and start.
