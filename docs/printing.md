# Printing

From an idea to a print. Claude does the clicking; you do the hands-on parts.

1. **Start.** Say "start a print project". Claude makes a folder in `~/Documents/3d-print-projects/` (sub-folders like `greek-mythology/medusa-coin` are fine) and asks what you want to print. What you agree on goes into the project's `SPEC.md`, so you can come back to it, or print it again, any time without the old chat. `PROJECT.md` shows where the project stands.
2. **Get a model.** Put an STL in the project's `source/` folder. If you download one, Claude notes its licence and author in `PROJECT.md`. Claude checks that it fits the bed.
3. **Colours and slots.** Claude reads the four printer slots and matches each part's colour to a loaded spool. It asks only if a colour isn't loaded.
4. **View and size.** Claude opens a private 3D viewer of the model on the AD5X bed. Turn it, scale it freely (or X, Y and Z separately), or press **Fit to bed**, then press **Use this size** and tell Claude.
5. **Fill.** In the same message as the viewer, Claude shows how much filament each fill would take, from solid to almost hollow (for example "light, 5%: 184 g, 4:25 h · strong, 30%: 386 g, 9 h"), with its pick for this part. Tell Claude the size and the fill together, or just "go" for its pick. Small parts skip this.
6. **Slice.** Claude slices at that size (you never need OrcaSlicer) and updates the viewer with the exact time and filament (for example "2 h 10 min, 38 g").
7. **Printing.** Right after slicing, Claude uploads the file, checks the colours match the slots, marks the plate cleared if needed, and starts, without asking. Keep the plate empty and clean before you choose the size. Claude waits only if the printer is busy, the camera sees something on the plate, or the part needs glue first. Then one short message says what is printing and when it ends, plus a reminder only when it applies (check a spool for a big print). Ask "how is the print going?" any time for progress and a camera picture. When it finishes, take the print off, and Claude marks the plate clear.

## The print pane

A pane titled **הדפסה** opens when a project starts. It pops up again when the project moves to its next stage, and when a print starts, pauses, resumes, finishes, is cancelled or hits an error. It never takes the keyboard from the chat. It shows only:

- **The printer's state:** ready, printing, paused, done, cancelled, busy or error, with the nozzle and bed temperatures.
- **During a print:** a progress bar with %, layer N of M, time left and when it ends.
- **An error,** in red, with **תקן את זה**: Claude runs the recovery in the chat.
- **↗ SolidCraft:** Claude opens the project's design in SolidCraft, live, with the printer's loaded filaments to choose from.

Prints start from the chat, by Claude. The pane never sends commands to the printer itself. If it's closed, type `/print-pane`.

**On your phone or a second screen:** the pane's **↗ אפליקציה** button opens the **הדפסה** app: the same state in its own window. Install it once from Claude desktop (setup gives you the link); while it runs on the Mac (it stays in the menu bar when you close its window), the same link in the Claude phone app or any browser shows the print live, with how old the reading is. It only shows: printing and replies stay in the chat with Claude.

In VS Code, make the Claude panel at least 800 pixels wide: the pane then sits beside the chat at full height, and you can drag its edge. In a narrower panel it sits above the prompt, 12 lines tall.

While a print runs, a short status line above the prompt shows progress, and a notice appears when the print starts, pauses, finishes or hits an error.

## What each OK means

| Kind | Examples | What Claude does |
| --- | --- | --- |
| Read only | status, camera, slots | Just does it, no question |
| Routine | load filament, set a slot's colour, light | One line, one OK, can be batched |
| Start a print | upload, clear plate, start | Just does it after slicing, then tells you what is printing |
| Big | pause, cancel, heat, level | A summary first, then your explicit OK |

## What is yours to do

Place spools, cut and insert the filament tip, remove the print, clean the plate. Claude tells you when.
