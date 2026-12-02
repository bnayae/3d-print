# Print pane: the print workspace beside the chat

Status: **approved** 2026-12-02 (approach and pane contents agreed in conversation; filament choice, Print button and talking back to Claude added at the user's request the same day). Builds "R1: print workspace inside the editor" from `2026-11-26-integration-learning-improvements.md`; differences from R1 are listed at the end.

## Why

The user finds it hard to follow chat text to understand where a print stands and whether anything is expected of them. They want the state shown **graphically**, before and during a print, and the 3D model shown **inside Claude**, with a way to open the full viewer in the browser. The pane must also **talk back to Claude**: choose the filament for each colour and start the print from the pane.

## Goals

- A pane titled **"הדפסה"** beside the chat in VS Code (also Claude Desktop; the terminal gets the same content where it can draw it). Hebrew, right-to-left.
- It shows, top to bottom:
  1. **"What you need to do now"**: one highlighted card. Either the user's next action ("reply 'print' in the chat", "remove the print from the plate"), or that nothing is needed ("Claude is slicing", "printing, nothing to do").
  2. **Stage tracker:** רעיון → מודל → גודל → חיתוך → מוכן להדפסה → הדפסה → משוב, the current stage highlighted.
  3. **The model:** a shaded picture that turns slowly by itself, rotate buttons (◀ ▶, from above), and a **"תלת-ממד מלא"** link that opens the full interactive viewer (the artifact) in the browser.
  4. **The four filament slots** as colour swatches, with material, "empty" marks, and the active slot during a print.
  5. **Print status:** progress bar, layer N of M, time left and the clock time it ends, nozzle and bed temperature, and an error in red with what to do.
  6. **Ready to print** (only at the `ready` stage): time, grams and end time; for each colour of the file a **filament choice** (a Select of the four slots, showing colour and material, empty slots marked); a **"the plate is empty and clean"** toggle; and a primary **"הדפס"** button, enabled only once the plate toggle is on.
  7. A quiet "updated N seconds ago" line, or "the printer is not reachable".
- **Talking back to Claude:** the pane sends the user's choices into the chat as a message from the plugin (`$.prompt.submit`), and Claude acts on them. Buttons that do this: **הדפס** (the start OK with the chosen filaments), **"תקן את זה"** on an error (asks Claude to run the recovery), and a button for each user todo that is a reply in the chat ("I removed the print").
- A **band above the prompt** while printing or paused: `🖨️ <project> · 41% · שכבה 30/123 · עוד ~9 דק׳`. **Toasts** on print started, paused, finished and error.
- It updates **by itself**; nobody has to ask Claude for status to see it.

## Non-goals

- **The pane never commands the printer itself.** It sends the user's choice to Claude, which does the upload, preflight, plate clearing and start, then verifies and reports in the chat, exactly as after a typed "print". So the safety steps and the chat record stay in one place. R1's light button is dropped (my call).
- No WebGL in the pane: no surface allows it (see Constraints). No drag-to-rotate on Desktop for now; possible later through Desktop's `Client` element.
- The kids' English pane ("R2: kids' English while printing") is separate work.

## Anti-goals (a failure even if it works)

- Stale state shown as current: an old "printing" while the printer is off. Every value carries its age, and an unreachable printer is said plainly.
- Alarms on known quirks, for example the warm-up slot report ("F4: `currentLoadSlot` shows the previous slot during warm-up").
- Secrets (serial, check code) in the pane, in files it reads, or in logs.
- Noise: a toast on every poll, or the pane stealing focus.

## Constraints (checked 2026-12-02)

- **VS Code pane elements:** Box, Text, Button, Input, Select, Svg, Link, Code, Markdown, Progress. No `Client` and no `Image`. An `Svg` is at most 131,072 characters and is drawn as an image: SVG animation runs, hover does not.
- **Links:** on VS Code only `https:` links open, so the "full 3D" link is the artifact URL. Artifacts open in the browser, not inside VS Code (tested 2026-12-02).
- **The hooks module** has no DOM or Node APIs. It reaches files with `$.fs`, runs programs with `$.process.run`, uses timers with `$.clock`, and finds its install folder with `$.plugin.root`. Text takes `dir: 'rtl'`.
- **Printer data:** `/detail` fields verified so far: `status`, `errorCode`, `rightTemp`/`rightTargetTemp`, `platTemp`, `printProgress`, `printLayer`, `matlStationInfo`. Others (total layers, elapsed and remaining time, file name) come from community docs and are read defensively until a live reply is recorded.
- **Camera:** an optional add-on that this printer doesn't have (`docs/ad5x-protocol.md`). The pane shows no camera picture in this version.

## Approaches considered

| Approach | Trade-off | Verdict |
| --- | --- | --- |
| **A. Pane with pre-rendered shaded views + link to the artifact** | Works in VS Code today; fixed angles (8 around + top) instead of free rotation | **Chosen** (user, 2026-12-02) |
| B. Real 3D inside the chat as an MCP App | Not documented for the VS Code extension | Rejected |
| C. The artifact viewer opened inside VS Code | Tested: it opens in the browser | Kept only as the "full 3D" link |

Within A, the views are **rendered by the Python toolkit when the viewer is built** rather than projected by the hooks module on each press (my call). This reuses the mesh loading and simplification in `viewer.py`, can be tested with pytest, and keeps the module thin. The cost is fixed angles.

## Design

### 1. `3dp status`: printer state as JSON (toolkit, read-only)

One envelope, `outputs`:

```json
{ "reachable": true, "state": "printing", "progress": 0.41, "layer": 30, "layers": 123,
  "elapsed_s": 2400, "remaining_s": 540, "nozzle": [218, 220], "bed": [60, 60],
  "error": null, "file": "hat.gcode.3mf",
  "slots": [{"slot": 1, "colour": "#FFFFFF", "material": "PLA", "has_filament": true}],
  "active_slot": 1, "checked_at": "2026-12-02T14:03:11" }
```

- `state` is one of `ready`, `printing`, `paused`, `completed`, `cancelled`, `error`, `busy`, `unknown`.
- An unreachable printer gives `ok: true` with `reachable: false` (normal when it's off), never an exception. A field missing from `/detail` is left out, never guessed.
- When `remaining_s` is missing, it is estimated from elapsed time and progress.
- Output goes through `redact`.

### 2. Pane views (toolkit, written by `3dp preview`)

`3dp preview` also writes `<project>/preview/pane/`:

- `view-000.svg` … `view-315.svg` (azimuth in 45° steps, elevation 25°) and `view-top.svg`;
- `views.json`: title, size in mm, parts with name and colour, and the list of files.

Rendering: a 2,000–3,000-triangle simplification of the parts, flat-shaded (Lambert, with a fixed light), and drawn back to front. Faces are merged into one `<path>` per (part, shade level) to save space. Each view has the bed outline under the model and a transparent background. All views share one scale, so turning doesn't zoom. Each file stays under 120,000 characters: if one is larger, the triangle budget shrinks until it fits.

### 3. Pane state: what stage, and whose turn (toolkit CLI, written by the skills)

`3dp pane set --project <dir> [--stage <stage>] [--todo-user <text> [--todo-reply <text>] | --todo-claude <text> | --todo-none] [--viewer-url <url>] [--build <build.json>]` merges into one small file, `$XDG_STATE_HOME/3d-print/pane.json` (default `~/.local/state/3d-print/pane.json`; my call: it's per-user state, not config and not project data). There is one active project at a time: the last one set. `3dp pane where` prints the file's path, so the module finds it without guessing. Contents: project folder, title, stage (`idea`, `model`, `size`, `slice`, `ready`, `printing`, `feedback`), todo `{who: user|claude|none, text, reply?}` (`reply`: the text its button sends), viewer URL, build file, `updated_at`.

The skills call it whenever the stage or the user's next action changes:

- **print-project:** when starting or resuming a project.
- **prep-print Step 3a, viewer shown:** user todo "choose a size in the viewer".
- **prep-print Step 3c, building:** Claude todo "slicing".
- **prep-print Step 4, ready to print:** user todo "reply 'print'".
- **prep-print Step 5, print started:** stage printing, no todo.
- **print-watch:** finished means user todo "remove the print"; on an error, the user todo the playbook gives; feedback stage after the print.

The pane also derives the stage from the printer: a running print shows the printing stage whatever the file says.

### 4. The hooks module (in the plugin: `hooks/hooks.json`, `hooks/register.tsx`, `types/`)

- **At session start:** register the `/print-pane` command and learn the state file's path (`3dp pane where`).
- **Running the toolkit:** `$.process.run(["uv", "run", "--project", `${$.plugin.root}/toolkit`, "3dp", ...])`, as the MCP server already does.
- **Polling:** read `pane.json` every 3 s (a file read). Run `3dp status` with `$.process.run` every 10 s while printing or paused, and every 60 s otherwise, only while the pane is shown or a print runs.
- **Opening:** the pane opens on its own (without focus) when `pane.json` names a new project or stage, once per change. It also pops up (without focus) when the todo becomes the user's, and on the printer changes that raise a toast (started, paused, finished, cancelled, error); status is polled whenever a project is active (user request, 2026-12-02). `/print-pane` opens it by hand.
- **Drawing:** the sections in Goals, Hebrew text with `dir: 'rtl'`. The model view turns by cycling the eight around-views every 2.5 s, and stops once the user presses a rotate button. The Desktop widget placement shows a short glance (todo card and progress).
- **Band and toasts** as in Goals; a toast only on a state *change*.
- **Folding** (user request, 2026-12-02): the model and the slots sections each have a header button that folds them. Both fold by themselves when the stage becomes printing and unfold when it ends; the user's toggles in between are kept. The model stops turning while folded.
- **State** in `$.state` (declared in `types/index.d.ts`); no secrets ever reach it.

### 5. Talking back to Claude: the Print button

- The ready card reads `print/build.json` (named in `pane.json` as `build`): seconds, grams per filament, and the build's tool → slot mapping, which preselects each Select.
- Pressing **הדפס** calls `$.prompt.submit` with a fixed, readable text, for example: `הדפס (מחלונית ההדפסה): צבע 1 (#FFFFFF) ← חריץ 1, צבע 2 (#C0392B) ← חריץ 3. המשטח ריק ונקי.` It also carries a machine-readable line: `print-pane: {"action":"print","project":"…","mapping":[{"tool":0,"slot":1},{"tool":1,"slot":3}],"plate_clear":true}`.
- After a press the button is disabled and the card says "נשלח ל-Claude" until `pane.json` changes, so a second press can't send it twice. If the session is busy, the message waits for the next turn (engine behaviour).
- **prep-print Step 4** treats that message as the Step 4 OK, but only when it comes from the print pane (origin plugin `3d-print`) and the project is at the `ready` stage. If the chosen slots differ from the build's mapping, Claude rebuilds with the new slots' colours (Step 3c, so the file's colours match the slots) and then goes on to Step 5 without asking again: the press already approved that mapping. If a chosen slot is empty or its material differs, Claude stops and says why in one line.
- **"תקן את זה"** sends `print-pane: {"action":"fix","error":"<code>"}` with a short Hebrew line. Claude runs `print-watch`'s playbook, and each physical step still gets its own OK in the chat.
- **Todo reply buttons** send the todo's reply text (for example "הורדתי את ההדפסה מהמשטח"), and Claude goes on as if it had been typed.

### Errors

- `3dp status` fails or times out: keep the last values, mark them stale, show "the printer is not reachable"; no repeated toasts.
- No views yet: "no model picture yet" in place of the picture.
- No `pane.json`: "no active project", plus the printer's idle state.

### Testing

- **pytest:** status parsing (printing, paused, completed, error, unreachable, missing fields), views (count, size limit, one scale, colours), and `3dp pane` (merge, validation, `--where`).
- **Module:** `claude plugin validate`, `tsc`, and `claude plugin test` with seeded state: each stage, printing, unreachable, no project; at the ready stage the Print button stays disabled until the plate toggle is on, a press submits the expected text and mapping once, and a changed Select changes the mapping.
- **Live acceptance** ("R1: print workspace inside the editor"): a print is started from the pane's Print button with a chosen filament, Claude reports it in the chat, and during the print the pane and band update by themselves with the right slots and stage. The module itself never calls a printer tool. Record a redacted live `/detail` reply as a test fixture and fix field names.

### Also in this change

- `skills/prep-print/references/ready-to-print.md` and Step 4: show the camera picture only when the printer has a camera (this one doesn't); the plate question is asked either way.
- User docs: a short "The print pane" section in `docs/printing.md`.

## Design B (chosen 2026-12-02)

Chosen from the options page (https://claude.ai/artifact/GRYnf17ebm85LNor5JDgwJ), with all three suggestions:

- The model and the slots are cards (rounded border). A folded card keeps a summary in its header: a tiny picture and the size for the model, one dot per slot (used ones ringed) for the slots.
- Views: front, angle, above and **below** as buttons (the current one primary), plus ◀ ▶ around and the turn toggle. **פתח ב-OrcaSlicer** runs `open -a OrcaSlicer <build project>`; a local action, not a printer command.
- Slots are drawn as four spools in one SVG. When a build exists, the slots it uses are lit with their grams (from `used_g` and the chosen mapping) and the rest are dimmed.
- Pictures are rendered as a palette PNG inside the SVG from a 60,000-triangle mesh (full detail, about 15 KB a view) instead of vector triangles from about 1,500 (holes in thin walls, about 115 KB).

## Changes made in OrcaSlicer (user decision, 2026-12-02)

The user's changes in OrcaSlicer win. The build details are also kept beside the project (`<name>.print3d.json`), because OrcaSlicer drops unknown files when it saves. `3dp build` refuses to overwrite a project saved after its build.json (`--discard-slicer-changes` overrides). `3dp reslice <project>` slices the project as saved, packages it, and rewrites build.json keeping the mapping. The pane compares the two modification times every tick; when the project is newer it shows **השתמש בשינויים מ-OrcaSlicer** (a `use-slicer-changes` message to Claude) and Print is blocked until the reslice.

## Preview design A, "studio" (chosen 2026-12-02)

From the preview options page (https://claude.ai/artifact/AFGAWFmCY5qeC4v6mKrey2). The picture fills the card on a studio backdrop baked into the SVG (radial gradient, floor shadow on side views). The VS Code webview maps a Box to flex CSS only (no `position`, no offsets, no `hover`; read from its webview, 2.1.334), so nothing floats. The design is kept as a dark stage card (`backgroundColor`, round border): the views as a segmented control above the picture on the right (the current view a filled button, the others `dimColor`, which the editor draws as outlined ghost buttons) with the turn toggle on the left; under the picture ◀ ▶ on the right and the open buttons on the left, all ghost buttons. The picture's side follows the pane's width (`bodyColumns` × 7.5 px less padding, 160–400 px; 150 px inline). Checked by a Playwright preview that draws the dumped tree with the webview's own Box mapping and CSS. Views pill at the top right; ◀ ▶ at the bottom right; **⤢ תלת-ממד** and **↗ OrcaSlicer** as two identical secondary buttons at the bottom left (the full viewer opens with `open <url>`, no longer a Link). The current view always has the primary style, also after turning with the arrows: any turn but the front marks "זווית", with its degrees when not 45°. The pane opens on the angle view.

## Hebrew first (user, 2026-12-02)

Everything sits on the right by default. Column boxes holding pictures, buttons or selects use `alignItems="flex-end"`; rows use `flexDirection="row-reverse"` (a header's title on the right, its summary on the left); SVG drawings (spools, dots) put slot 1 on the right. Text takes `dir="rtl"`. The test "cards hold their content on the right" guards the main boxes.

## Differences from R1

- No light button. Start comes from the pane, but through Claude (section 5), not as a printer command.
- The stage tracker uses "מוכן להדפסה" in place of "בדיקת פילמנט" (the feed test was removed on 2026-12-02).
- The 3D preview is pre-rendered by the toolkit, not projected in the module.
- No camera picture (no camera on this unit).
- The "cards on tool rows" from R1 are not part of this change.

## Left to the builder

Colours, spacing and shade levels; the exact triangle budget; the Desktop widget glance; the wording of the Hebrew labels within the meanings above.

### Pane height and colour pickers (2026-12-02)

- **Height:** where the pane sits is the VS Code extension's choice, read from its webview (2.1.334): a Claude panel at least 800 px wide docks the pane beside the chat at full height, resizable by dragging; a narrower panel seats it inline above the prompt at a fixed 12 lines (`max-height: 12lh`), ignoring the `rows` asked. So inline the pane draws compact (a 160 px picture) and says to widen the Claude panel; docked, the picture fills the pane's width. On the terminal the pane still asks two thirds of the rows (`paneRows`).
- **Colour pickers:** each colour of the print is a row: a swatch of the filament in the chosen slot (a dashed ring when the slot is empty), then a picker whose options read "חריץ 2 · PLA · ירוק". Colours are named (nearest of a short list of spool colours), never shown as hex codes, and the picker has no label, so nothing is said twice.

### The picture is removed (2026-12-02)

After four rounds the in-pane viewer (pictures, views, turning, a studio stage) still did not look good or fit in the VS Code pane, so the user chose to drop it. The model section is now only the two buttons, **⤢ תלת-ממד** (the full viewer in the browser) and **↗ OrcaSlicer**. The pane no longer reads `views.json` or the view SVGs, has no auto-turn timer, and no longer asks for a height (VS Code ignores it). The sections above about pictures, views and the studio stage describe what was removed.

