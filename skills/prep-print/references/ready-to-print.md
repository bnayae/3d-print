# Starting a print: no OK, one report

prep-print Step 4 starts the print as soon as the build is done, and Step 5 sends **one** short message about it, in the user's language. There is no "ready to print" question and no OK (user decision, 2026-12-07, replacing the one-OK message of 2026-12-02, which itself replaced the pre-print question list and the filament feed test). Its job: say what is printing, and remind only what applies to *this* print.

## When Claude waits before starting

Only these stop the start (prep-print Step 4, item 1):

- the printer is busy (printing, paused, error);
- the camera picture (when there is a camera; this AD5X has none) shows a part or debris on the plate;
- **glue** applies: the part touches the plate with a small area (footprint under about 20 × 20 mm), is tall and narrow (height over 3× the smallest base side), or an earlier print of this project came loose (`log.md`). Glue must go on before the start, so say "add a thin layer of glue stick where the part sits and tell me", and start when they say done.

Nothing else is asked.

## The report, in this order

1. **The print, in 2–3 lines:** name, time and the clock time it ends ("about 2 h 10 min, done around 18:40"), grams, colour → slot ("white → slot 1, red → slot 2"), the start options in plain words ("leveling: off"), and the name on the printer.
2. **Reminders, only when they apply** (zero is normal):
   - **Spool amount:** when one filament needs more than 100 g (`used_g` in `build.json`), or that slot ran out before (`log.md`). "Slot 2 (red) needs about 140 g; check the spool isn't nearly empty." The printer cannot see how much is left on a spool; a run-out pauses the print and `print-watch` recovers it.
   - **A long print:** more than 6 hours, one line on when it ends.

Never add: questions, a list of things that passed, or "everything looks good".

## Start options (Claude decides, states them in line 1)

| Option | Default | On when |
| --- | --- | --- |
| `leveling` | off | the user says the printer was moved or the plate was changed, the last print came loose, or there is no earlier print in any project's `log.md` |
| `flow_calibration` | off | a new material or brand was just loaded (`set_slot` changed the material) |
| `first_layer_inspection` | off | the user asks for it |

The user can ask for any of them in advance ("print it with leveling").

## Example (English; send it in the user's language)

> Printing: sorting hat, 2 h 10 min (done around 18:40), 38 g. White → slot 1, red → slot 2. Leveling off. On the printer as sorting-hat-1207-1630.gcode.3mf.
