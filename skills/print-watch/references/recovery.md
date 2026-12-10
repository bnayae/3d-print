# Recovery playbooks

**Retries:** a retry of a routine action may reuse the user's OK only when it follows immediately and nothing changed (same slot, same action). Any retry of a high-impact action (`cancel`, `clear_plate` outside a print start, `pause`, `resume`, `set_temperature`, `level`, `send_gcode`) needs a fresh summary and a fresh explicit OK. Starting a print again (`upload`, `start_print`) needs no OK (user decision, 2026-12-07); it always uploads again under a new name.

Each playbook: what it means (say it to the user in one or two plain sentences, in their language), what Claude checks with read-only tools, then the fix. Every physical step follows the pattern: recommend + why → one OK → act → verify → report. Tools are the ad5x MCP tools.

## Material run out with `hasFilament` true

**What it means:** the IFS sensor only sees filament at the slot's inlet. It can say "filament present" while the filament is broken, tangled, or not reaching the toolhead. This happened on slot 1 in a real print.

1. `printer_status`: confirm the state (usually paused) and which slot/tool was active. `ifs_slots`: see that slot's material, colour and `hasFilament`.
2. `camera_snapshot`: is the print still attached and fine? If not, recommend `cancel` instead.
3. Ask the user to check the spool by hand: is there filament left, is it tangled or crossed on the spool, is the tip at the slot inlet intact? (hands-on)
4. If the spool is empty: user places a new spool and inserts the tip into the slot until it is gripped; Claude records it with `set_slot(slot, material, colour)` if it changed (routine).
5. Feed-test: `load_slot(slot)` (routine, one OK). Verify `ok` in the result and a `camera_snapshot` showing the colour at the nozzle.
6. If the load fails with a timeout, go to **Feed timeout** below.
7. When it loads: `resume` (high-impact; check the camera first that the part is still attached). Verify with `printer_status` that it is printing again.

There is no feed test before a print (user decision, 2026-12-02); the load in step 5 above is the test, done only when a feed has actually failed.

## E0103 "channel N feeding timeout"

**What it means:** the IFS pushed filament from slot N but it did not arrive at the toolhead in time. In a real print this happened on channel 4 while `hasFilament` was true; the likely cause was a leftover piece of filament stuck in the 4-in-1 tube (where the four slot tubes join before the toolhead), blocking the new filament.

1. `printer_status` for the error code and state; `ifs_slots` for slot N.
2. If a load is still running or stuck, `cancel_load` (routine, one OK).
3. Try to pull the filament back: `unload_slot(N)` (routine). Verify the result.
4. Hands-on, guided step by step: open the slot's tube connection at the IFS, pull the filament out of slot N, cut the tip clean at an angle (a bent or swollen tip catches), and check the 4-in-1 tube for a leftover piece of filament; push it out if one is there. Wait for the user to say done.
5. Re-insert the tip into slot N until gripped, then `load_slot(N)` (routine, one OK). Verify `ok` and a `camera_snapshot` showing the colour at the nozzle.
6. If it still times out: try another slot for that colour (move the spool, then `set_slot`, and use that slot in the mapping), and suggest checking the tube for kinks.
7. If the print was paused for this, `resume` (high-impact) after a camera check. If it happened while starting a print, start again through prep-print Step 4.

## Control refused / "Control failed"

**What it means:** the printer accepts one controlling connection at a time. Another app (FlashPrint, OrcaSlicer's device tab, the FlashForge phone app) is holding it.

1. Ask the user to close FlashPrint and OrcaSlicer (or its Device tab) and to close the FlashForge app on their phone, then wait about 30 seconds.
2. Retry with a read-only call (`printer_status`), then repeat the action that failed under the retry rule at the top: a routine action may reuse its OK if retried right away with nothing changed; a high-impact action gets a fresh summary and a fresh OK.
3. If it still fails: suggest a printer restart (hands-on: power off, 10 seconds, on) and retry.

## No route to host

**What it means:** macOS is blocking Claude from reaching devices on the local network, or the printer is off / on another network.

1. Ask the user to open **System Settings → Privacy & Security → Local Network** and turn on the switch for **Claude** (and for the terminal or editor running Claude Code, if listed). Restarting Claude may be needed after the change.
2. Check the printer is on and on the same Wi-Fi as the Mac; its IP address is on the printer's network screen. If it changed, update `AD5X_HOST` in `~/.config/3d-print/printer.env` (never show or log the serial or check code in that file).
3. Retry `printer_status`.

If the error mentions the API or credentials instead, the printer may not be in LAN-only mode or the serial/check code is wrong: ask the user to check the printer's network settings and `printer.env`.

## Plate not cleared after a finished or cancelled print

**What it means:** after a job ends, the printer waits for confirmation that the plate is empty before it starts anything new. `printer_status` / `preflight` show the state as completed or cancel.

1. Ask the user to remove the print (hands-on).
2. `camera_snapshot`, show it, and ask the user to confirm the plate is physically empty. Never call `clear_plate` on the camera image alone: a print left on the plate gets hit by the nozzle.
3. `clear_plate` (high-impact). Verify with `printer_status` that the state is ready.

## Pause overnight and resume

**What it means:** pausing keeps the job, so it can continue later, but the part may cool and shrink a little, which can leave a visible line or, rarely, lift the part off the plate.

1. Recommend finishing in one go if the remaining time allows; otherwise pause at a good moment (not during a fine detail).
2. `pause` (high-impact, with summary: file, progress, remaining time). Verify with `printer_status` (paused) and a `camera_snapshot`.
3. Tell the user not to touch the part or the plate, and to leave the printer on.
4. Next day: `camera_snapshot` and `printer_status` first. If the part is still firmly attached, `resume` (high-impact). If the part has lifted or moved, recommend `cancel` instead, then the plate-clearing steps above.
5. After resuming, take a snapshot a few minutes later to check the new layers sit on the old ones.

## Stuck on "uploading file" or "unpacking file"

**What it means:** the printer took the file but hangs while opening it for the start. It never recovers by itself; only a power cycle clears it. There are two causes, and the fix depends on which one:

- **The sliced settings** (proven on 2026-12-07, the winterland landscape): a file with **adaptive cubic infill and `infill_combination` on** hung in 5 of 6 starts. A new name, leveling off, a fresh upload after a power cycle, and upload and start in one request (`printNow`) all hung too. Re-sliced with the template's crosshatch infill and no combination (the rest unchanged), it printed first time. Every file that has ever printed had crosshatch and no combination. `3dp build` and `3dp reslice` now warn about both settings.
- **A one-off hang with a normal file** (2026-11-29 and 12-03, Real Reel, crosshatch): after a power cycle, the same bytes under a new name printed.

**Signs:** right after `start_print`, `printer_status` times out (TCP 8899), HTTP 8898 and the camera refuse, ping still works. A good start also goes quiet while the file is opened, for about a minute, so silence alone proves nothing.

1. **Watch, don't guess.** Poll in the background until the printer answers again, up to 5 minutes (e.g. `nc -z -G 3 <host> 8898` every 15 s). If it answers and `printer_status` shows printing, the start worked. Otherwise ask the user one thing: does the screen show heating and printing, or "uploading file"?
2. **Power cycle** (hands-on): turn the printer off, wait 10 seconds, turn it on. If they can, delete the stuck file on the printer's screen. Then `printer_status` until it is ready.
3. **Check the file before trying again.** Read its slicer settings: `unzip -p "<file>.gcode.3mf" Metadata/plate_1.gcode | grep -aE "^; (sparse_infill_pattern|infill_combination) ="` (or the `3dp build` warnings).
   - **Adaptive cubic or `infill_combination = 1`:** don't send that G-code again. Build again with the same command plus `--set sparse_infill_pattern=crosshatch --set infill_combination=0` (keep the density, walls and the rest). Tell the user in one line that the time and grams change (the landscape went from 4:09 h / 196 g to 5:23 h / 225 g), then print it through prep-print Step 4.
   - **Template infill, first hang of this file:** print it again through prep-print Step 4 (`upload` gives it a new name).
   - **Template infill, the same file hung twice:** stop retrying. Compare its settings with a file that printed: `diff` the `; CONFIG_BLOCK_START` … `; CONFIG_BLOCK_END` part of both `plate_1.gcode` files. Change what differs back to the template's value, one setting at a time, and record each try in `log.md`. Each try costs the user a power cycle, so never try something already ruled out.
4. **Already ruled out** as causes (2026-12-07, one change at a time): the file name, leveling, upload and start in one request, file size (a larger file printed), the long `EXCLUDE_OBJECT_DEFINE` line (`exclude_object = 0` still hung), and how much of the bed the part covers.
5. **Last resort**, when a re-sliced file still hangs: copy the `.gcode.3mf` to a USB stick and start it on the printer's screen. That skips the network entirely and tells a file problem apart from a network one.

Retrying the print needs no OK (it is a print start); the power cycle is the user's.

## File missing from `list_files`

**What it means:** the printer lists only the 10 newest files; older ones drop off the list and the tools cannot find them by name. They may still be stored on the printer.

1. Find the local `.gcode.3mf` in the project's `print/` folder (or `print/build.json` → `package`).
2. `upload` it again (it gets a new name, so it never collides with a hidden older copy) and verify with `list_files`.

## Everything printed in one colour

**What it means:** the print started without a slot mapping, so the printer used slot 1 for every tool.

1. If still early, recommend `cancel` (high-impact) and the plate-clearing steps.
2. Restart through prep-print Step 4 (a new OK), always passing `mappings` for every tool, after `preflight` with the same mapping.
