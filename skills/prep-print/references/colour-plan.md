# Colour plan: as few colour changes as possible

Every multi-colour model gets a colour plan before it is built. The rule: **fewest colour changes for the result the user asked for.** Changing colour on many layers is bad practice, and the default build does exactly that when parts of different colours sit side by side on one plate.

## Why it matters

On the AD5X each colour change cuts the filament, unloads it, feeds the next slot and purges the old colour into the prime tower: 120–700 mm³ of waste per change (about 0.15–0.9 g, depending on the colours; dark → light purges the most), plus time on every change. Each change is also one more chance of a failed feed, which stops the print.

The printer changes colour **on every layer where two colours are printed**. Two parts 50 mm tall at 0.2 mm, side by side in two colours, means about 250 changes: hours of extra time and often more filament purged than the parts use.

## Count the changes first

Changes ≈ the sum, over all layers, of (number of colours on that layer − 1).

- Find the height range of each colour from its parts (`3dp inspect` gives `bbox_mm`; check how the parts sit in the model: side by side, stacked, or one inlaid in another).
- Layers with one colour cost nothing. Only the height where colours **overlap** counts.
- When the numbers are close, build both versions and compare `seconds` and `total_g` in `build.json` (Orca's estimate includes the changes and the purge).

## Choose, in this order

1. **Separate parts → one colour per plate.** When the colours are on parts that are already separate (separate STL files, or pieces that are assembled after printing) and each part has its own spot on the bed, print all the parts of one colour on one plate, then the next colour on the next plate. Zero changes. The cost is a plate swap between prints, done by the user anyway.
2. **Group what you can.** A model with some single-colour parts and one multi-colour part: put the single-colour parts on their own plate(s), so only the multi-colour part pays for changes.
3. **Colour that stays in a few layers is fine.** Text or a logo on the top or bottom face, a band a few layers high, a base in one colour and the rest in another, also when they are separate STL files stacked on each other (a ring or text sitting on a base): the changes are limited to those layers. Keep these on one plate.
4. **Colour that runs up the whole height** (a side stripe, eyes on a figure, two colours side by side in one part): expensive. Say so with the numbers, and offer the cheaper version: as a separate part (only when we design the model, see `print-project`), fewer colours, or one colour.

Never cut a single part into pieces only to save colour changes, and never change a third-party model's geometry for it without asking.

## Several plates

- Name the projects by plate: `print/<name>-plate1.3mf`, `print/<name>-plate2.3mf`, ... (one `3dp build` each, with only that plate's `--part` and `--colour` values, so each file is single-colour where possible).
- **Build and print one plate at a time.** `print/build.json` describes the plate being printed; build the next plate only after the previous one finished and the plate was cleared.
- Each plate gets its own viewer (`3dp preview` with only its parts) and its own Step 4 message and OK. "What the user sees is what prints" applies per plate.
- Order: the plate the user wants first (often the biggest or most visible part), otherwise the longest plate first, so a failure shows up early.
- Write the plan into `PROJECT.md` (**Status**: "plate 1 of 3: white parts"; **Next step**: the next plate) and the decision into `SPEC.md` **Decisions**, so a later session continues with the next plate.

## Telling the user

Decide, don't ask. One line in the Step 3a message, with the numbers that made the choice, e.g.:

> 2 plates: white parts first (1:40 h), then the red ones (0:50 h), instead of one plate with about 250 colour changes (+2:10 h, +38 g waste).

The user may still ask for one plate; then build it and record that choice.
