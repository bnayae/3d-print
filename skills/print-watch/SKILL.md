---
name: print-watch
description: This skill should be used when the user asks about a running or finished print on the FlashForge AD5X, or wants to control it or recover from an error, e.g. "how is the print going", "show me the print", "how long is left", "pause the print", "resume", "stop the print", "cancel the print", "printer error", "material run out", "E0103", "feeding timeout", "control refused", "no route to host", or in Hebrew "מה מצב ההדפסה", "כמה זמן נשאר", "תראה לי את ההדפסה", "תעצור את ההדפסה", "תמשיך הדפסה", "בטל הדפסה", "יש שגיאה במדפסת", "נגמר החומר". It reports status and progress with a camera snapshot, pauses, resumes or cancels with the right confirmation, and runs recovery playbooks.
---

# print-watch: status, control and recovery

Report how a print is going, control it (pause, resume, cancel) and walk the user through recovery when something goes wrong.

## Ground rules

- **Language and people.** Read `~/.config/3d-print/user.md` if it exists: the preferred language, how to format it, and who in the household may use a project. Find out who is using this project (an adult or a child), record the role under **People** in `PROJECT.md` (names and other personal details go only in the project's `_private/` folder, which git ignores), and use the language rule below.
- **Reply in Hebrew, right to left.** Every reply is in Hebrew unless the user asks for another language (then keep to it until they say otherwise, and record it in the profile's `## Language`); a profile that names another language sets that as the default instead. Hebrew must read fully right to left: start every line, bullet and heading with a real Hebrew word, and put Latin text, numbers, code, paths and URLs mid-sentence. Never write direction marks (RLM, U+200F) in any form: the chat shows them as raw text such as `\u200F`. No tables. Explanatory boxes (such as "Insight") are in Hebrew too. Keep file names, commands, tool names and error codes unchanged.
- Plain words for a user new to 3D printing; one sentence on why a step matters; mark the suggested answer "(recommended)".
- Printer tools are the ad5x MCP tools. Read-only ones (`printer_status`, `ifs_slots`, `list_files`, `file_tools`, `camera_snapshot`, `preflight`) need no permission; call them freely instead of asking the user what the printer shows.
- **Physical-action pattern** for every other call: recommend + explain why → one clear OK → act → verify (result fields, `printer_status`, `camera_snapshot`) → report in plain words. Routine (`load_slot`, `unload_slot`, `cancel_load`, `set_slot`, `extrude`, `home`, `set_light`): one line, batchable. High-impact (`pause`, `resume`, `cancel`, `set_temperature`, `clear_plate`, `level`, `send_gcode`): summary, then an explicit OK. Starting a print (`upload`, `clear_plate` as part of the start, `start_print`) takes no OK: it runs through `prep-print` Step 4 (user decision, 2026-12-07).
- Do printer actions over the network for the user; send them to the printer only for hands-on work (spool, filament tip, tube, removing a print, cleaning the plate).

## Status report

1. Call `printer_status`. From the `detail` section read the state (e.g. ready, printing, pause, completed, cancel), progress, elapsed and remaining time, current layer, temperatures and any error code; from TCP `progress` read the byte/layer progress if `detail` is unavailable.
2. Call `camera_snapshot` and look at it: is the print attached, are layers clean, any spaghetti (loose strands), blobs or a part knocked over? If the light is off and the image is dark, offer `set_light(true)` (routine).
3. If the project folder is known, read `print/build.json` for the expected time and grams.
4. Reply in 2–4 lines, e.g. "62% done, about 48 minutes left, layer 81 of 130. The camera shows clean layers and the part is firmly on the plate." Then mention only what needs attention.

If `detail` is unavailable (no serial/check code configured), say what is missing and report from the TCP part.

## Pause, resume, cancel

| Action | Level | Recommend when | Explain before acting |
| --- | --- | --- | --- |
| `pause` | high-impact | something looks wrong but may be fixable, a spool needs a check, the user leaves for a while | the nozzle parks; a long pause can leave a visible line on the part |
| `resume` | high-impact | the cause of a pause is fixed | check the camera first: the part must still be attached |
| `cancel` | high-impact | the print has clearly failed (detached, spaghetti, wrong colours) | cannot be undone; the job is lost and the plate must be cleared afterwards |

For each: show the file name, progress and what will happen, get the explicit OK, call the tool, then verify with `printer_status` (state changed) and a `camera_snapshot`, and report.

After a print **finishes or is cancelled**, the printer will not start another job until the plate is cleared:

1. Ask the user to remove the print (hands-on; let the plate cool a few minutes and flex it if it is a flexible plate).
2. Take a `camera_snapshot`, show it, and ask the user to confirm the plate is physically empty.
3. Call `clear_plate` (high-impact) and verify with `printer_status` that the state is ready.

When the print **finishes**, record the stage: `3dp pane set --project "<project>" --stage feedback --todo-user "הורד את ההדפסה מהמשטח"` (run through `uv run --project "${CLAUDE_PLUGIN_ROOT}/toolkit"`), and ask in the chat to take the print off the plate. The user's reply ("הורדתי") starts the plate steps above.

Then check the result against **Acceptance** in `SPEC.md` with the user, and record the outcome: a short entry in the project's `log.md` (what went well, what failed, per part), the **Status** in `PROJECT.md`, and any decision for next time (for example "print the tip slower") in `SPEC.md` **Decisions**.

## When something goes wrong

Match the symptom and follow the playbook in **`references/recovery.md`**:

| Symptom | Playbook |
| --- | --- |
| "material run out" while the slot shows filament | Material run out with `hasFilament` true |
| E0103 / "channel N feeding timeout" | Feed timeout |
| "control refused" / "Control failed" | Control refused (another app connected) |
| "No route to host" | No route to host (macOS Local Network) |
| Printer will not start a new job, state completed/cancel | Plate not cleared |
| Wants to stop overnight and continue tomorrow | Pause overnight and resume |
| File missing from `list_files` | Older file dropped from the list |
| Everything printed in one colour | Missing slot mapping |

A message with a `print-pane: {"action":"fix","error":"<code>"}` line comes from the print pane's "תקן את זה" button: run the matching playbook as if the user had asked. While a playbook needs the user's hands, set the pane todo to that step (`3dp pane set --project "<project>" --todo-user "<the step>"`), so it shows beside the chat.

Before a playbook's physical steps, still follow the physical-action pattern. If no playbook matches, report the exact error text, take a `camera_snapshot`, pause if the print is at risk (with OK), and explain what is known and what is not; do not guess at raw G-code.

## Additional resources

- **`references/recovery.md`** — step-by-step recovery playbooks with the tools to call and the checks to make.
