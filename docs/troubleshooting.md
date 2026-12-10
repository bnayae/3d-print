# Troubleshooting

| What you see | What it means | Fix |
| --- | --- | --- |
| "No route to host" | macOS is blocking the local network, or the printer is off / on another Wi-Fi | System Settings → Privacy & Security → Local Network → turn on **Claude** and restart it. Check the printer is on and on the same Wi-Fi. If its IP changed, update `AD5X_HOST` in `printer.env`. |
| "Control refused" / "Control failed" | The printer talks to one app at a time | Close FlashPrint, OrcaSlicer's Device tab and the phone app. Wait 30 s and retry. Still failing: power the printer off for 10 s, on again. |
| Credentials / API error | LAN Only is off, or serial or check code is wrong | Turn on LAN Only (Settings → Network) and re-check both values in `printer.env`. |
| `ad5x` not connected in `/mcp` | Plugin not loaded, or `uv` missing | The plugin is per folder: in that folder say `install the 3d print plugin here` (or run `claude plugin install 3d-print@3d-print --scope project` there), open a new session, and check `uv --version`. |
| `3dp` says "no template" | You haven't made the first template yet | See [Getting started](getting-started.md#2-make-your-first-template). |
| "Material run out", but the slot shows filament | The sensor only sees the slot inlet; the filament may be tangled or broken further in | Check the spool by hand. Claude then feed-tests the slot and resumes. |
| E0103 "channel N feeding timeout" | Filament did not reach the nozzle, often a leftover piece stuck in the 4-in-1 tube | Claude unloads the slot. You cut the tip clean, check that tube for a stuck piece, and re-insert. Claude loads again and resumes. |
| Printer won't start a new job | The last print is still "on the plate" in its memory | Remove the print, confirm the plate is empty, Claude clears the plate. |
| Everything printed in one colour | The print started without slot mapping | Cancel early, then print again; Claude always sets the mapping. |
| Printer screen stuck on "uploading file" or "unpacking file" | Some slicer settings (adaptive cubic infill) hang it; sometimes it is a one-off | Turn the printer off and on (delete the file on its screen if you can). Claude checks the file's settings, slices it again if needed, and sends it under a new name. |
| File missing from the printer's list | It keeps only the 10 newest files | Ask Claude to upload it again. |
| Need to stop for the night | A pause keeps the job but the part cools | Ask Claude to pause. Next day it checks the part is still stuck down, then resumes (or cancels if it lifted). |

Anything else: tell Claude the exact error text. It will take a camera picture and suggest a next step.
