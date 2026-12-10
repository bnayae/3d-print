# Fill options: less filament where strength allows

Date: 2026-12-10. Status: approved by the user (the flow); the details marked "my call" are Claude's.

## Intent

Every print uses the template's 30% crosshatch fill, so massive parts (a thick base, a landscape) cost far more filament and time than they need. The user wants each print to use as little filament as its strength allows: mostly empty inside (walls, a few internal posts), or a light fill like 10%, balanced against strength, and chosen together with the user.

## Where the choice happens (user decision)

The size message of prep-print (Step 3a, the viewer) also shows 2–4 fill options, each with grams, time and strength in a few words, and Claude's pick. The user answers size and fill in one reply. Printing still needs no OK.

## Evidence (Winterland landscape, 2026-12-10, same settings except the fill)

| Fill | Time | Grams |
| --- | --- | --- |
| 30% crosshatch (template) | 8.9 h | 386 |
| 10% crosshatch | 5.4 h | 225 |
| 5% crosshatch | 4.4 h | 184 |
| lightning 10% | 4.1 h | 156 |
| 0% | 4.3 h | 159, top unsupported |

Below about 155 g the skin (walls, top and bottom layers) dominates; only changing the shape saves more.

## Design

- **`3dp fill-options`** (my call: a command, so the option set is defined once, in code, next to `HANG_RISKS`). Same arguments as `3dp build`. It builds each option into `print/fill/<key>/` and prints one envelope: per option its key, label, `--set` values, seconds, grams, a strength note and `tested_on_printer`. It also says whether asking is worth it: skip the choice when the strongest and lightest options differ by under 10 g or 10%, and use the template silently.
- **Options** (my call):
  - `strong`: template, 30% crosshatch. For parts that carry load.
  - `balanced`: 10% crosshatch. Display parts that get handled.
  - `light`: 5% crosshatch. Display parts that only sit.
  - `hollow`: lightning 10%: walls plus posts only under the top surfaces. **Not yet tested on the AD5X** (an irregular fill, like the adaptive cubic that hung it on 2026-12-07): offered only with "one short test print first", until a test passes and it is marked tested in code.
- **Claude's pick** comes from `SPEC.md`: load or function → `strong` (or `balanced`); decorative → the lightest tested option. Grips keep their own rule (4 walls).
- **After the choice:** `3dp build` with the option's `--set` values at the chosen size, always into `print/` (my call during the build, replacing "reuse the option's build when the size is unchanged": one more slice keeps `print/build.json` the one record of what prints).
- **Designed parts** (print-design): a rule in `design-for-print.md`: massive bodies are designed hollow from the start where the shape allows (shelled, with ribs or posts under wide tops), since the slicer cannot remove the skin.

## Non-goals

- Different fills for different parts of one plate (one fill per build).
- Automatic strength calculation: the strength note is a plain-words judgement.
- Changing a model's shape that the user downloaded.

## Approaches considered

1. **Skill only** (Claude runs `3dp build` three times with different `--set`): no code, but the option set drifts between sessions and the grams are read by hand.
2. **`3dp fill-options` command** (chosen): one call, consistent options, testable, knows which patterns are safe on this printer.
3. **Fill choice in the viewer page**: the page would need every option's estimate and a new control; more work for the same single reply.
