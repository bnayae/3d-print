# Printing

From an idea to a print. Claude does the clicking; you do the hands-on parts and say OK.

1. **Start.** Say "start a print project". Claude makes a folder in `~/Documents/3d-print-projects/` (sub-folders like `greek-mythology/medusa-coin` are fine) and asks what you want to print. What you agree on goes into the project's `SPEC.md`, so you can come back to it, or print it again, any time without the old chat. `PROJECT.md` shows where the project stands.
2. **Get a model.** Put an STL in the project's `source/` folder. If you download one, Claude notes its licence and author in `PROJECT.md`. Claude checks that it fits the bed.
3. **Colours and slots.** Claude reads the four printer slots and proposes which part uses which slot. You confirm, or load a spool where it says.
4. **View and size.** Claude opens a private 3D viewer of the model on the AD5X bed. Turn it, scale it freely (or X, Y and Z separately), or press **Fit to bed**, then press **Use this size**.
5. **Slice.** Claude slices at that size (you never need OrcaSlicer) and updates the viewer with the exact time and filament (for example "2 h 10 min, 38 g").
6. **Pre-print questions.** Plate clean? Plate type? Glue? Level the bed first? Each comes with a recommended answer.
7. **Upload.** Claude copies the file to the printer. It does not start printing.
8. **Check and test.** Claude runs a preflight check, then feeds a little filament from each slot you need, so a bad spool shows up now, not at hour two. If the last print is still "on the plate", it asks you to confirm the plate is empty first.
9. **Start and watch.** After a summary and your explicit OK, the print starts. Ask "how is the print going?" any time for progress and a camera picture. When it finishes, take the print off, and Claude marks the plate clear.

## What each OK means

| Kind | Examples | What Claude does |
| --- | --- | --- |
| Read only | status, camera, slots | Just does it, no question |
| Routine | load filament, set a slot's colour, light | One line, one OK, can be batched |
| Big | upload, start, pause, cancel, clear plate, heat, level | A summary first, then your explicit OK |

## What is yours to do

Place spools, cut and insert the filament tip, remove the print, clean the plate. Claude tells you when.
