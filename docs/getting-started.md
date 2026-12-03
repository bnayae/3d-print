# Getting started

Do this once, about 10 minutes. Install the plugin first (see the [README](../README.md)).

## 1. Connect the printer

1. **Turn on LAN Only mode** on the printer (Settings → Network). It lets your computer control the printer over Wi-Fi, and it shows the **check code**.
2. Note the printer's **IP address** (Settings → Network) and its **serial number** (Settings → About, or the label on the back).
3. Create the folder and the file `~/.config/3d-print/printer.env` (keep it private, never share or commit it). First run `mkdir -p ~/.config/3d-print`, then put this in the file:
   ```
   AD5X_HOST=192.168.1.50
   AD5X_SERIAL=your-serial-number
   AD5X_CHECK_CODE=your-check-code
   ```
   Optional: add `PROJECTS_DIR=~/somewhere` to keep projects somewhere other than `~/Documents/3d-print-projects`.
4. **Allow local network access** (macOS): System Settings → Privacy & Security → Local Network → turn on **Claude** (and your terminal or editor if listed). Restart Claude.
5. **Close FlashPrint, OrcaSlicer's Device tab and the FlashForge phone app** whenever Claude works with the printer. The printer talks to one app at a time.

## 2. Make your first template

**Why:** the printer only accepts files that look exactly like OrcaSlicer's own. You make one such file once, and the plugin copies its layout for every print.

1. Open OrcaSlicer. Choose the printer **FlashForge AD5X 0.4 nozzle**, filament **PLA**, layer height **0.20 mm**.
2. Add any small single-colour model (a 20 mm cube is fine) and click **Slice plate**.
3. Menu **File → Export → Export plate sliced file**. Save it as, say, `~/Downloads/template.gcode.3mf`. (A `.gcode.3mf` is a sliced file: model plus print instructions.)
4. Run (with your own paths):
   ```
   uv run --project "/path/to/3d-print/toolkit" 3dp setup --from "/Users/you/Downloads/template.gcode.3mf" --material PLA
   ```
   You should see `"ok": true`. For other filaments (PETG, TPU) repeat with their own file and `--material PETG`.

## 3. Check it works

Say **"set up 3D printing"**. Claude checks the printer config, OrcaSlicer, the template and your profile, writes the projects folder's `CLAUDE.md`, and tells you what's missing. It also turns the plugin on only in the projects folder and its projects: open Claude there from now on. Run it again after every plugin update.

Or check by hand:

1. Type `/mcp`: `ad5x` should say **connected**.
2. Ask **"What's the printer status?"** You should get the printer state and the four filament slots.

**Watch prints from your phone or a second screen:** setup gives you a link to the **הדפסה** app. In Claude desktop open it, choose **Install as app**, and click **התחל לעדכן** once. Open the same link in the Claude phone app to see the print.

Something failed? See [Troubleshooting](troubleshooting.md). Otherwise say **"start a print project"**, or read [Printing](printing.md).

*For developers:* the plugin is off in its own repo. To try the working copy, run `claude --plugin-dir "/path/to/3d-print"`.
