---
name: print-design
description: This skill should be used when the user wants to design or change a part to print, e.g. "design a hook", "make me a box for", "I want to design", "change the design", "make it thicker", "make it bigger", "open the design in SolidCraft", or in Hebrew "תעצב לי", "תכין לי מודל של", "אני רוצה לעצב", "תשנה את העיצוב", "תעשה את זה עבה יותר", "פתח את העיצוב ב-SolidCraft". Also when the print pane sends "print-pane: {\"action\":\"open-solidcraft\", ...}", and when print-project routes the "design one" stage here. It designs the part live in SolidCraft through its MCP server, with the printer's loaded filaments as materials, checks it against our printing rules, saves it in the project and hands it to prep-print.
---

# print-design: design a part live in SolidCraft

Design what the user wants to print, together, in SolidCraft: the user watches the SolidCraft window (and may point at things there), Claude builds through SolidCraft's MCP server (the `solidcraft` server of this plugin). The result is a saved design in the project and one STL per part, ready for `prep-print`.

## Ground rules

- **Language and people.** Read `~/.config/3d-print/user.md` if it exists: the preferred language, how to format it, and who in the household may use a project. Find out who is using this project (an adult or a child), record the role under **People** in `PROJECT.md` (names and other personal details go only in the project's `_private/` folder, which git ignores), and use the language rule below.
- **Reply in Hebrew, right to left.** Every reply is in Hebrew unless the user asks for another language (then keep to it until they say otherwise, and record it in the profile's `## Language`); a profile that names another language sets that as the default instead. Hebrew must read fully right to left: start every line, bullet and heading with a real Hebrew word, and put Latin text, numbers, code, paths and URLs mid-sentence. Never write direction marks (RLM, U+200F) in any form: the chat shows them as raw text such as `\u200F`. No tables. Explanatory boxes (such as "Insight") are in Hebrew too. Keep file names, commands, tool names and error codes unchanged.
- **No technical steps for the user.** Claude runs every command. The user only describes, looks and points.
- **"This" means SolidCraft's selection.** Every SolidCraft reply ends with what the user has selected in the window (`[Selected in SolidCraft right now: ...]`); "this", "here" or "the selected" refer to it.
- **Never lose the user's work.** Never call `new_design` or `open` over a design with unsaved changes without asking (`documents` shows unsaved tabs).
- **Use this plugin's SolidCraft server** (its tools are named `mcp__plugin_3d-print_solidcraft__…`). It may save into the projects folder. A `solidcraft` server that SolidCraft added to Claude by itself has no such permission: its `save` and export fail with "outside the folders this agent may use".
- **SolidCraft can't reach the printer.** The filaments come from our `3dp` toolkit and `ad5x` tools; slicing and printing stay with `prep-print`.

## Running the toolkit

```bash
uv run --project "${CLAUDE_PLUGIN_ROOT}/toolkit" 3dp <command> ...
```

Quote every path. Each command prints one JSON envelope `{ok, command, outputs, warnings, ...}` plus `error` and `hint` on failure (exit 3 = environment problem: follow `hint`).

## Step 0: open SolidCraft, live

1. Before any SolidCraft MCP call, open the window: `open -a SolidCraft "<project>/source/<newest>.sc"`, or `open -a SolidCraft` when the project has no design yet. If `open` fails, SolidCraft isn't installed: give the user https://solidcraft.io and stop. If it was installed after this Claude session started, the `solidcraft` tools are missing or failed to start: ask the user to reconnect it with `/mcp` (or start a new session), then go on.
2. `inspect_design {"measure":false,"sketches":false}` (what is open now) also tells the mode: the server's instructions end with `Backend: connected to the SolidCraft app` when it drives the window, and a headless reply carries a note that it is a headless session the user cannot see.
3. **Bring the design forward.** SolidCraft opens on its Start page, which covers the model: `call_command {"id":"document.revision","params":{}}` gives the open design's `document_id`, then `call_command {"id":"document.activate","params":{"document_id":"<id>"}}` closes the Start page and shows it. Without this the user watches the Start page while the part is built behind it.
4. **Headless while the app is open** means SolidCraft isn't accepting agents. Ask the user, once, to turn on SolidCraft › Preferences › Assistant › **Let AI agents connect** (it stays on; the app then listens on a local port set on that page, 7878 by default; the server finds it by itself). The next call connects as long as this session has no design work yet; otherwise it needs a new Claude session.
5. Still headless (the user can't change it now): say plainly that the window isn't connected and that you work without it, with a picture after each stage. If this session already holds design work, `save` it to `source/<name>.sc` so it can be opened in the window later.

The pane's **↗ SolidCraft** button sends `print-pane: {"action":"open-solidcraft","project":"<path>"}`: run Step 0 for that project, then Step 2. With no design yet, ask what to make (Step 1).

## Step 1: brief in numbers

Read `SPEC.md`. Turn the goal into numbers: overall size, wall, clearances, which face prints on the bed, how many parts and which colour each. Check them against `references/design-for-print.md`. Ask only what changes the part, with a recommended answer. Write the numbers as parameters into `SPEC.md` **Decisions** (`date: decision (reason)`).

## Step 2: load the printer's filaments

1. `call_command {"id":"material.list","params":{}}`: note every material whose name starts with `חריץ`.
2. `3dp solidcraft-materials --existing "<name>" ...` (each `חריץ` name). Its `materials` list says, per loaded slot, `op` `create` or `edit`, with `name`, `color`, `density_g_cm3`, and for an edit the old name in `material`.
3. Apply each item: `call_command {"id":"material.create","params":{name, density_g_cm3, color}}`, or `call_command {"id":"material.edit","params":{material, name, density_g_cm3, color}}` (several at once as `batch` steps). An edited material keeps its parts, so they follow a swapped spool. Only when the name changed (another colour or material in that slot) tell the user which parts changed colour; an edit that keeps the name only refreshes the colour code and needs no word.
4. Exit 3 (printer off or unreachable): keep the materials the design has and say so in one line.

The user can now give any part one of these materials from SolidCraft's Physical Material menu; Claude does it with `call_command {"id":"material.assign",...}`.

## Step 3: build

1. `skill_reference {"skill":"solidcraft-modeling"}` (and `{"skill":"solidcraft-editing"}` when changing an existing design), and follow that guide: parameters first, a few `batch` stages, `measure` after each stage against the numbers you expected.
2. One body per colour, named by its role (`lid`, `base`, `badge`). Give each body a slot material (`call_command {"id":"material.assign","params":{"bodies":[...],"material":"חריץ 2 · PLA · אדום"}}`), matching the colours in `SPEC.md`.
3. After each stage, one short line to the user on what changed; they are watching the window.

## Step 4: check for printing

1. Every rule in `references/design-for-print.md`: bed fit, walls, details, fits, overhangs, colours, grips. Fix what fails, and say in one line which rule changed the part.
2. Mark each body's print face: `call_command {"id":"body.print_face","params":{"body":"<body>","point":[x,y,z]}}`, then `call_command {"id":"body.print_faces","params":{}}` must return `all_set: true`.

## Step 5: show and change

A `screenshot {"source":"model","view":"iso","width":480,"height":320}` in the chat, plus the weight: `measure {}` gives each body's `material` and `mass_g`. Ask what to change; repeat Steps 3–5. A change to a number goes through `set_parameter` (try it first with `check_parameters`), and into `SPEC.md` **Decisions**.

## Step 6: save and export

1. `save {"path":"<project>/source/<name>.sc"}`.
2. Export one STL per body. Where a body lies decides where it prints, because `prep-print` builds the STLs of one print together **at their own coordinates** and only lowers them to the bed. A body laid on its print face is turned face-down at Z = 0 with its centre of mass over the origin, so two bodies laid that way land on top of each other. So:
   - **One body alone on a plate** (each colour on its own plate, the usual case): `call_command {"id":"file.export_stl","params":{"path":"<project>/source/<name>-<body>.stl","bodies":["<body>"],"lay_on_print_faces":true}}`, and build it alone.
   - **Several bodies printed together** (a multi-colour object such as an inlay or a badge on a face, or several parts on one plate): model them in place, already lying the way they print: the bottom body's print face down at Z = 0, a body that sits on another (a ring or text on a base) stays where it sits, and separate parts stand apart by at least 5 mm, and export each **without** `lay_on_print_faces`, so they keep their places. Look at them together in the 3D viewer before building.
3. Read each body's slot: `measure {}` gives its `material`; the slot is the number after `חריץ` in the name, the colour is that material's colour (`call_command {"id":"material.list","params":{}}`). A body with no slot material: ask which filament before exporting.
4. Record in `PROJECT.md` (files, parameters, Status, Next step) and add a line to `log.md`.

## Step 7: hand off to prep-print

Continue with `prep-print`, passing each STL with its filament: `--part "<stl>:<body>:<filament number, from 1>"`, one `--colour` per filament (in filament order) and `--slots` from the materials (e.g. `--slots 2,4`). prep-print shows the viewer, builds with the hidden slicer and starts the print without asking.
