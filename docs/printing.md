# Printing

From an idea to a print. Claude does the clicking; you do the hands-on parts and say OK.

1. **Start.** Say "start a print project". Claude makes a folder in `~/Documents/3d-print-projects/` (sub-folders like `greek-mythology/medusa-coin` are fine) and asks what you want to print. What you agree on goes into the project's `SPEC.md`, so you can come back to it, or print it again, any time without the old chat. `PROJECT.md` shows where the project stands.
2. **Get a model.** Put an STL in the project's `source/` folder. If you download one, Claude notes its licence and author in `PROJECT.md`. Claude checks that it fits the bed.
3. **Colours and slots.** Claude reads the four printer slots and matches each part's colour to a loaded spool. It asks only if a colour isn't loaded.
4. **View and size.** Claude opens a private 3D viewer of the model on the AD5X bed. Turn it, scale it freely (or X, Y and Z separately), or press **Fit to bed**, then press **Use this size** and tell Claude.
5. **Slice.** Claude slices at that size (you never need OrcaSlicer) and updates the viewer with the exact time and filament (for example "2 h 10 min, 38 g").
6. **Ready to print.** One short message: what will print, a camera picture of the plate, and one question: is the plate empty and clean? A reminder appears only when it applies (glue for a small base, check a spool for a big print). Reply **print**.
7. **Printing.** Claude uploads the file, checks the colours match the slots, marks the plate cleared if needed, and starts. Ask "how is the print going?" any time for progress and a camera picture. When it finishes, take the print off, and Claude marks the plate clear.

## The print pane

A pane titled **הדפסה** opens when a project starts, and pops up again when it's your turn or when the printer starts, pauses, finishes or hits an error. It never takes the keyboard from the chat. It shows:

- **What you need to do now.** If it's a reply, there's a button for it.
- **The stages:** idea, model, size, slicing, ready to print, printing, feedback.
- **The model:** two buttons. **⤢ תלת-ממד** opens the full 3D viewer in your browser, and **↗ OrcaSlicer** opens the sliced project in OrcaSlicer if you want to adjust it yourself. Save there (⌘S) and the pane offers **השתמש בשינויים מ-OrcaSlicer**: Claude slices your saved project, and Print waits until it has.
- **The four filament slots, as spools.** The ones this print uses are lit, with the grams each needs; the rest are dimmed.
- **Folding:** the model and the slots fold away when a print starts, so progress is on top. Press their headers to open them, and they open again by themselves when the print ends. A folded header still shows the essentials: the print's colours as dots, and the model's size.
- **During a print:** progress, layer, time left and when it ends.

When a print is ready, choose the filament for each colour, tick **the plate is empty and clean**, and press **הדפס**. The pane sends your choice to Claude, which uploads, checks and starts the print and reports in the chat. The pane never sends commands to the printer itself. If it's closed, type `/print-pane`.

**On your phone or a second screen:** the pane's **↗ אפליקציה** button opens the **הדפסה** app: the same state in its own window. Install it once from Claude desktop (setup gives you the link); while it runs on the Mac (it stays in the menu bar when you close its window), the same link in the Claude phone app or any browser shows the print live, with how old the reading is. It only shows: printing, choosing filament and replies stay in the chat with Claude.

In VS Code, make the Claude panel at least 800 pixels wide: the pane then sits beside the chat at full height, and you can drag its edge. In a narrower panel it sits above the prompt, 12 lines tall.

While a print runs, a short status line above the prompt shows progress, and a notice appears when the print starts, pauses, finishes or hits an error.

## What each OK means

| Kind | Examples | What Claude does |
| --- | --- | --- |
| Read only | status, camera, slots | Just does it, no question |
| Routine | load filament, set a slot's colour, light | One line, one OK, can be batched |
| Start a print | upload, clear plate, start | One "ready to print" message, one OK for all three: reply "print" or press **הדפס** in the pane |
| Big | pause, cancel, heat, level | A summary first, then your explicit OK |

## What is yours to do

Place spools, cut and insert the filament tip, remove the print, clean the plate. Claude tells you when.
