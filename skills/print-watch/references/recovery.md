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

## Stuck on "uploading files" or "unpacking file"

**What it means:** the printer hung while taking in or opening the file. Seen 2026-11-29, 12-03, 12-06 and 12-07, each time with a file name the printer already held (sent again, or printed again from its list): the stored copy is left half-written and every later try with that name hangs too. The same bytes under a new name worked every time. Signs: right after `start_print` the printer stops answering (TCP 8899 times out, HTTP 8898 and the camera refuse), ping still works.

1. Ask the user to read the printer's screen. If it shows "uploading files" or "unpacking file" for more than about 5 minutes, it will not recover by itself.
2. Hands-on: power the printer off, wait 10 seconds, turn it on. If the user can, delete the stuck file on the printer's screen (file list).
3. `printer_status` until it is ready, then start again through prep-print Step 4: `upload` sends the file under a new name. Never `start_print` the old name again.

## File missing from `list_files`

**What it means:** the printer lists only the 10 newest files; older ones drop off the list and the tools cannot find them by name. They may still be stored on the printer.

1. Find the local `.gcode.3mf` in the project's `print/` folder (or `print/build.json` → `package`).
2. `upload` it again (it gets a new name, so it never collides with a hidden older copy) and verify with `list_files`.

## Everything printed in one colour

**What it means:** the print started without a slot mapping, so the printer used slot 1 for every tool.

1. If still early, recommend `cancel` (high-impact) and the plate-clearing steps.
2. Restart through prep-print Step 4 (a new OK), always passing `mappings` for every tool, after `preflight` with the same mapping.
