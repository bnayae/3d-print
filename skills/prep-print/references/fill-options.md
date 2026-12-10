# Fill options: as little filament as the strength allows

User decision, 2026-12-10: every print should use as little filament as its strength allows, and the fill is chosen with the user in the size message (prep-print Step 3a). `3dp fill-options` slices the print once per option and reports grams and time.

## The options

| Key | Fill | Strength | Use for |
| --- | --- | --- | --- |
| `strong` | 30% crosshatch (the template) | solid feel | parts that carry load, get dropped or screwed |
| `balanced` | 10% crosshatch | firm | display parts that get handled, lids, toys |
| `light` | 5% crosshatch | the walls carry it | parts that only stand: bases, landscapes, figures |
| `hollow` | lightning 10%: walls, plus thin posts only under the top surfaces | lightest; a hard press on a wide face can dent it | big decorative parts |

All set `infill_combination=0`. The walls (3), top (5 layers) and bottom (3 layers) stay as the template has them: that skin is what makes a part strong and smooth, and it is also the floor on filament. Below the skin's weight only a change of shape saves more (open the underside, thinner walls in the design): that is `print-design`'s job, not the slicer's.

Fully empty (0%) is never an option: a wide flat top needs something under it, because the printer can bridge only about 10–20 mm in mid-air. Lightning is exactly "hollow with a few stems": it builds posts only where a top surface needs holding up.

## Which one to pick

Read `SPEC.md` (Goal, Requirements):

- **Load, function, grips, screws, anything that gets dropped:** `strong` (or `balanced` for small loads). Grips keep their own rule: `--set wall_loops=4` (prep-print Step 1); it still applies on top of any fill.
- **Decorative, display, stands on a shelf:** `light`; `hollow` when it is tested on this printer (below).
- **Unsure:** `balanced`.

Say the pick and the reason in a few words. The user can change it in their reply.

## Wording (send in the user's language)

> Fill (at the original size): **light, 5%: 184 g, 4:25 h** (my pick: it only stands on a shelf) · balanced, 10%: 225 g, 5:23 h · strong, 30%: 386 g, 8:57 h · hollow with posts: 156 g, 4:06 h (needs a 10-minute test print first).

One line, the pick first. No table in the chat.

## Hollow (lightning) is not yet tested on this AD5X

Adaptive cubic, another irregular fill, hung the printer on "uploading file" (2026-12-07, `print-watch` `references/recovery.md`). Until lightning has printed once, `fill-options` marks it `tested_on_printer: false`:

- Offer it only with "needs a short test print first", never as your pick.
- If the user picks it: first print a test piece. Make a 40 × 40 × 15 mm box (`uv run --project "${CLAUDE_PLUGIN_ROOT}/toolkit" python -I -c "import trimesh; trimesh.creation.box(extents=[40, 40, 15]).export('<project>/print/fill/lightning-test.stl')"`), build it with `--set sparse_infill_pattern=lightning --set sparse_infill_density=10% --set infill_combination=0`, and print it through Step 4 (it takes about 10 minutes).
  - It starts printing (the printer answers again and `printer_status` shows printing): cancel it once the first layers are down (it has done its job), record "lightning passed the start test" in the project `log.md`, tell the user the plugin should mark lightning tested (`FILL_OPTIONS["hollow"]["tested_on_printer"]` in `toolkit/src/print3d/fill.py`), then print the real part with `hollow`.
  - It hangs on "uploading file": recover (power cycle), print the real part with `light`, and record that lightning hangs the printer (it belongs in `pipeline.HANG_RISKS`).

## Example: Winterland landscape (2026-12-10, 205 × 210 mm, one colour)

| Option | Time | Grams |
| --- | --- | --- |
| strong | 8:57 h | 386 |
| balanced | 5:23 h | 225 (what printed on 2026-12-07) |
| light | 4:25 h | 184 |
| hollow | 4:06 h | 156 |

`light` saves 52% of the filament and half the time against the template; the landscape only carries small houses, so it is the pick.
