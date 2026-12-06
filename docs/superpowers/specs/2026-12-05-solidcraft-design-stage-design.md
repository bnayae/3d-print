# SolidCraft as the design tool, and a minimal print pane

Status: **draft** 2026-12-05, for the user's approval (questions answered the same day). Approach chosen in conversation: a `print-design` skill with SolidCraft's MCP server shipped in the plugin (option 1), live in the SolidCraft window by default (option A). The pane change was asked for the same day.

## Why

The user wants to design anything they want to print, together with Claude, instead of only finding models. They installed **SolidCraft** (solidcraft.io), a parametric CAD app with a built-in MCP server, and want it to be the default design tool. They want to watch the model appear and point at things in its window, while Claude does the modelling through MCP.

They also want the path to the printer to rely on SolidCraft and our own printer tools, with OrcaSlicer's window kept only as a backup for when something goes wrong, and possibly removed later.

The print pane should shrink to what matters while printing (did it start, how far along, how long is left) plus one way into SolidCraft.

## Facts this design rests on (checked 2026-12-05)

- **SolidCraft 0.55.0** (commit `021f7159`), `/Applications/SolidCraft.app`, bundle id `io.tangencylabs.solidcraft`. Its CLI is `Contents/MacOS/solidcraft-cli`. The app ships `LICENSE-MIT` and `LICENSE-APACHE` ("SolidCraft contributors").
- **MCP server:** `solidcraft-cli mcp` (stdio). It **bridges to the open app** when SolidCraft is running; otherwise it starts headless, and the first call after the app starts is bridged, as long as the headless session has no design work yet. The app accepts agents only when Preferences › Assistant › **Let AI agents connect** is on (it then listens on 127.0.0.1:7878; `--control <port>` turns it on for one run). The mode shows in the server's instructions (`Backend: connected to the SolidCraft app at …`) and in a headless note on replies; `version` exists but is not among the core tools Claude gets (checked live 2026-12-05). Tools: `batch`, `execute`, `call_command`, `find_commands`, `measure`, `inspect_design`, `body_topology`, `screenshot`, `compare_picture`, `export`, `save`, `open`, `new_design`, `set_parameter`, `check_parameters`, `skill_reference`, and others (35 with `--all-tools`).
- **File access:** by default the server may only write to SolidCraft's recovery folder and a temp folder. Saving into a project folder needs `--allow-path <dir>` (tested: `save` to another folder was refused). With `--allow-path`, save and export into the project work when bridged to the app too (checked live 2026-12-05).
- **SolidCraft registers itself** as a user-scope `solidcraft` server in `~/.claude.json` (seen 2026-12-05, likely its "Add SolidCraft to AI apps" preference). That server has no `--allow-path`; the skill uses the plugin's server.
- **SolidCraft's own agent guides** (`solidcraft-modeling`, `-editing`, `-checking`, `-mechanisms`, `-sheetmetal`, `-reporting`) ship with the app, are served by `skill_reference` and change with each version.
- **Printing in SolidCraft:** `body.print_face` marks the face a body prints on. `file.export` with `lay_on_print_faces: true` writes STL or 3MF lying on that face at Z = 0. `file.send_to_slicer` hands the file to a slicer program found on the computer (`file.slicers` lists them). `file.open_in_easyprint` uploads to Printables' online slicer.
- **Materials and colours:** `material.create {name, density_g_cm3, color}` makes a physical material for the design. `material.assign {bodies, material}` gives it to bodies, and the user can do the same from SolidCraft's Physical Material menu. `material.edit` changes one and `material.list` lists them. Mass comes from the density. `appearance.assign` colours bodies or faces without a material.
- **SolidCraft has no printer connection and no slicer.** No FlashForge, OctoPrint or Moonraker support. So it cannot send to the AD5X, read its slots or control it.
- **What we already have:** the plugin's `ad5x` MCP server (our code) reads status and slots, uploads, starts, pauses and cancels. `3dp build` slices with the **OrcaSlicer engine from the command line** (no window) and takes STL parts: `--part STL:NAME:FILAMENT` and `--colour`.
- `solidcraft-cli mcp setup` would write the server into `~/.claude.json`, which is user scope.

## Goals

1. **Design in SolidCraft, live.** In any folder that has the plugin, Claude can design a part in SolidCraft through MCP while the user watches the SolidCraft window. If SolidCraft is closed, Claude opens it before the first design call. If it can't be opened, the design is made headless and Claude says so.
2. **A `print-design` skill** owns the design stage: from the idea in `SPEC.md` to parts ready for `prep-print`.
3. **The printing knowledge** SolidCraft's guides lack is written once, in `skills/print-design/references/design-for-print.md`.
4. **The default path to the printer:** SolidCraft design → STL per part, lying on its print face → `prep-print` (`3dp build` with the hidden OrcaSlicer engine, colours to slots, viewer, one OK) → our `ad5x` tools upload, start and monitor.
5. **OrcaSlicer's window is a backup only.** It is never part of the normal flow.
6. **Per-folder setup.** The SolidCraft server and the skill come with the plugin, so the user-level `install-3d-print` skill already brings them to any folder. It and `print-setup` also check that SolidCraft is installed and say how to get it if not.
7. **The printer's filaments in SolidCraft.** The filaments loaded in the IFS appear in the open design as materials, one per loaded slot, so the user (or Claude) can give any part one of them. The chosen material decides the part's colour on screen, its slot at print time, and its weight estimate.
8. **A minimal print pane:** monitoring plus a button that opens SolidCraft.

## Non-goals

- Sending from SolidCraft straight to the printer. SolidCraft can't. If a future SolidCraft gains a printer connection or a slicer, we revisit it (upstream review "watch for").
- Replacing the OrcaSlicer engine. Nothing else on this machine slices for the AD5X with IFS colours.
- `send_to_slicer` and Printables EasyPrint. The first opens OrcaSlicer's window; the second uploads the model to a cloud service made for Prusa printers.
- Configuring OrcaSlicer's own Print button (the earlier idea). It is shelved now that OrcaSlicer's window is a backup.
- Copying SolidCraft's agent guides into our repo. We read them through `skill_reference`, so they stay in step with the installed version.

## Anti-goals (a failure even if it works)

- Work done headless while the user thinks they are watching: the skill reads the mode (the server's `Backend:` line, or the headless note on replies) and says plainly when it is not live.
- A design that discards the user's unsaved work in SolidCraft: `new_design` and `open` only after asking, as SolidCraft's own guide says.
- A part that can't print: a wall thinner than the nozzle can lay, a grip that comes apart, a part bigger than the bed. The skill checks against `design-for-print.md` before export.
- SolidCraft installed at user scope, or written into `~/.claude.json`.
- Secrets (serial, check code) passed to SolidCraft or written into a design file.

## Approaches considered

1. **A `print-design` skill + SolidCraft's server in the plugin's MCP list (chosen).** Design gets its own home and its own trigger ("design me a hook"). `print-project` stays a short router. One more skill to maintain.
2. **Only a reference file inside `print-project`.** Less to write, but `print-project` grows, and a direct design request doesn't load it.
3. **SolidCraft's own `mcp setup` and its guides only.** No work, but user scope (against the per-folder rule) and no printing knowledge.

## Design

### 1. Connecting SolidCraft (plugin MCP server)

- `.claude-plugin/plugin.json` gets a second entry in `mcpServers`, `solidcraft`, started through the toolkit: `uv run --project ${CLAUDE_PLUGIN_ROOT}/toolkit python -m print3d.solidcraft` (a module, not a `3dp` command: its stdout is the MCP channel, so it must never print the JSON envelope). It passes `--all-tools`: the core list leaves out `screenshot`, `save`, `set_parameter`, `check_parameters` and `documents`, which the skill uses.
- `print3d.solidcraft` finds the CLI. In order: `SOLIDCRAFT_CLI`, then `/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli`, then the app found by bundle id (`mdfind`). It then replaces itself with `solidcraft-cli mcp --allow-path <projects folder>`, where the projects folder comes from the same config `3dp env` uses, plus a second `--allow-path` for the folder Claude runs in when that lies outside the projects folder (never the home folder or root).
- If SolidCraft is not installed, it exits with one clear line on stderr, so `/mcp` shows why the server failed. Nothing else in the plugin depends on it.
- **Live by default:** the skill opens the app (`open -a SolidCraft`, with the project's `.sc` file if there is one) **before** the first design call. Then it reads the mode from the server's instructions (`Backend: connected to the SolidCraft app`) or the headless note on replies. If the server already started headless with work in it, the skill saves that work to the project, opens the file in the app, and goes on live.

### 2. The `print-design` skill

- **Triggers:** "design …", "make me a …", "change the design", "make it thicker / bigger", and the Hebrew equivalents ("תעצב", "תכין לי מודל של", "תשנה את העיצוב"). Also when `print-project` routes the "design one" stage there.
- **Ground rules:** the same language and people rules as the other skills (Hebrew, right to left). No technical steps for the user. The user may point at things in SolidCraft: its replies carry the current selection, so "this" means that selection.
- **Steps:**
  1. **Brief:** read `SPEC.md`. Turn the goal into numbers (size, wall, clearances, colours, which face it prints on), and write them as parameters into `SPEC.md` **Decisions**. Ask only what changes the part.
  2. **Open SolidCraft live** (section 1). Read SolidCraft's guide with `skill_reference {"skill":"solidcraft-modeling"}` (and `-editing` for changes to an existing design), and our `design-for-print.md`.
  3. **Load the filaments** (section 2a), then **build** following SolidCraft's guide: parameters first, a few `batch` stages, `measure` after each stage against the expected numbers. Each colour is its own body, named after its role (e.g. `lid`), with the slot's material assigned. The user may change a body's material in SolidCraft at any time; the export step reads what is assigned.
  4. **Check for print:** every rule in `design-for-print.md` (bed fit, minimum wall, clearances, overhangs, grips). Then mark each body's print face with `body.print_face` and confirm with `body.print_faces` (`all_set: true`).
  5. **Show:** a `screenshot` (iso) in the chat, and the user is watching the window anyway. Ask for changes; repeat steps 3–5.
  6. **Save and export:** `save` to `source/<name>.sc`. Export STL per body with `lay_on_print_faces: true` to `source/<name>-<body>.stl`. Bodies that belong together in one multi-colour print (an inlay, a top-face badge) are exported **together**, in the model's own coordinates, so they stay aligned. Record the files and parameters in `PROJECT.md`, and add a line to `log.md`.
  7. **Hand off** to `prep-print`, passing each STL with its colour and its slot (`--part`, `--colour`, `--slots`), read from the material assigned to each body. A body with no slot material is asked about before export.
- **Changing a design later:** open `source/<name>.sc` in the app, change parameters (`set_parameter`, `check_parameters` first), then re-export. `SPEC.md` **Decisions** records the change.

### 2a. The printer's filaments in SolidCraft

- **When:** after SolidCraft is open and live, before the first build step, and again when the user asks ("רענן את הפילמנטים") or when `printer_status` shows different slots than the design has.
- **How:** Claude reads the slots with the `ad5x` `printer_status` tool. For each slot that has filament, it creates or updates a material in the open design with `material.create` / `material.edit`:
  - **Name:** `חריץ <n> · <material> · <colour name>` (e.g. `חריץ 2 · PLA · אדום`). The slot number leads, so the name stays unique and says where it prints. Colour names come from a small table of common filament colours, falling back to the hex code.
  - **Colour:** the slot's hex colour.
  - **Density:** from the material (PLA 1.24, PETG 1.27, ABS 1.04, ASA 1.07, TPU 1.21 g/cm³), so `measure` gives grams.
- **Empty slots** get no material. A slot whose spool changed since the last sync gets its material edited in place, so bodies that use it follow. Claude then tells the user which parts changed colour.
- **The design keeps the materials** when saved, so `source/<name>.sc` records which slot each part was meant for. At print time `prep-print`'s existing check (the file's colours against the loaded slots) still runs, because spools may have changed since.
- **Not from SolidCraft alone:** SolidCraft can't read the printer, so the sync always goes through Claude and our `ad5x` tools. A design opened in SolidCraft without Claude shows the materials as last synced.

### 3. `references/design-for-print.md` (our printing knowledge)

- **The machine:** AD5X build volume 220 × 220 × 220 mm, 0.4 mm nozzle, four IFS colours.
- **Walls and small details:** minimum wall 1.2 mm (3 lines). Thin features at least 0.8 mm. Embossed or engraved text at least 0.6 mm deep and 5 mm tall.
- **Fits:** clearance 0.2–0.3 mm per side for a sliding fit, 0.4–0.5 mm for a loose one. Holes print slightly small, so add 0.1–0.2 mm to their diameter.
- **Overhangs and the first layer:** keep overhangs ≤ 45°. Chamfer the edges that touch the bed instead of rounding them. Add a 0.3–0.5 mm chamfer on the bottom edge against the first layer spreading out ("elephant's foot"). Keep bridges short.
- **Colours:** moved here from `print-project` (one part per colour where the design allows; colour inside one part limited to a few layers).
- **Grips between parts:** moved here from `print-project`, unchanged (firm, one-way, strong where the load is).
- `print-project` keeps a one-line pointer to this file for downloaded models.

### 4. Routing and setup

- **`print-project`:** the "find a model, or design one" stage offers both. Design goes to `print-design`.
- **`print-setup`:** `3dp env --check` adds a `SolidCraft` check (CLI found). Its fix line says how to get it (solidcraft.io).
- **`install-3d-print`** (user level): after installing the plugin in a folder, it reports whether SolidCraft is installed. No other change, since the server comes with the plugin.
- **CLAUDE.md blocks** written by `3dp env` and `3dp init`: add `print-design` to the list of skills.

### 5. The minimal print pane

The pane keeps its title, its Hebrew right-to-left layout and the band above the prompt. It shows only:

1. **Header:** the project title, a **"↗ SolidCraft"** button, and the existing "↗ אפליקציה" button.
   - The SolidCraft button **sends a chat message from the plugin** (`$.prompt.submit`, like "תקן את זה"): "open the design in SolidCraft". Claude then opens the app with the project's newest `source/<name>.sc` (or a new design), checks it is live, and loads the printer's filaments (section 2a). A plain `open -a` from the pane couldn't load the filaments, because only Claude reaches both the printer and SolidCraft.
   - All design work then happens through Claude, which drives the open app over MCP.
2. **Printer state** in one line: idle / heating / printing / paused / done / error.
3. **While printing:** progress bar with %, layer N of M (as asked: "x of n layers, the progress bar and %"), time left and the clock time it ends.
4. **On error:** the error in red and the **"תקן את זה"** button (sends the recovery request to Claude, as today).
5. **"Updated N seconds ago"**, or "the printer is not reachable".

**Removed from the pane** (my proposal, to confirm). The filament slots move out of the pane: the loaded filaments are seen and chosen in SolidCraft (section 2a), and Claude reports them on request. Also removed: the stage tracker, the model pictures and the "תלת-ממד" link, the "ready to print" card with the filament choice, the plate toggle and the **הדפס** button, the OrcaSlicer button and the "use the changes from OrcaSlicer" notice. Starting a print stays in the chat, with the one "ready to print" message and one OK. The OrcaSlicer backup is opened by Claude when asked ("open it in OrcaSlicer").

The code for the removed parts goes away, along with its tests. `3dp pane set` keeps its fields, so the skills don't change their calls.

The **הדפס** button is named in several rules that must change in the same commit: the repo's `CLAUDE.md` (the pane's button counts as the start OK), the projects-folder block in `environment.py`, `prep-print`'s ready-to-print step and `docs/printing.md`. After the change, the start OK is the user's reply in the chat only.

## Licences and records

- **`UPSTREAMS.md`:** SolidCraft, licence MIT and Apache-2.0 as shipped in the app (confirm the app's own licence terms at its site). Pinned at 0.55.0 / `021f7159`, 2026-12-05. Use: **external program** the user installs; no code taken; its guides read at run time. Watch for: a printer connection or slicer, changes to `print_face` or export, MCP path rules, guide changes.
- **`THIRD_PARTY_NOTICES.md`:** nothing to add, since nothing is shipped.

## Testing

- **Toolkit:** `print3d.solidcraft` finds the CLI in each of the three ways and builds the right command line (exec mocked). It fails with a clear message when SolidCraft is missing. The `env` check reports SolidCraft.
- **Hooks:** pane tests updated to the new contents. The SolidCraft button submits its chat message. The right-to-left layout guard stays.
- **Filament sync:** a pure function from the `ad5x` slots to the material list (name, colour, density; empty slots skipped; a changed spool becomes an edit, not a new material), unit-tested in the toolkit as `3dp solidcraft-materials`, so the skill passes its output straight to `material.create` / `material.edit`.
- **By hand, once** (needs the app, not the printer):
  - A new session in a project folder: the `solidcraft` server is connected, and its instructions read `Backend: connected to the SolidCraft app` with SolidCraft open.
  - Design a 30 mm test box live; `save` and export into `source/` succeed (checks that `--allow-path` holds when bridged).
  - The slot materials appear in SolidCraft's Physical Material menu, and assigning one colours the box. Reading slots works while the printer prints.
  - `3dp build` takes the exported STL.
- **The first real print** through this path waits until the printer is free.

## Answered in conversation (2026-12-05)

1. **Progress in the pane:** layer N of M, with the progress bar and %. No count of past prints.
2. **Filaments:** the printer's loaded filaments go into SolidCraft as materials to choose from (section 2a), instead of a slots row in the pane.

## Left to the builder

- The exact Hebrew labels in the pane and the skill's example messages.
- How `print3d.solidcraft` reads the projects folder (the same helper `3dp env` uses).
- Whether `print-design`'s trigger list needs tuning after the first real sessions.
