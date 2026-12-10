# 3d-print plugin: design

Date: 2026-11-25 · Status: **approved by the user, 2026-11-25**

## 1. Intent: what this is for

A Claude Code plugin that takes the user from **an idea to a good physical print** on their FlashForge AD5X (4-slot IFS), as a **guided conversation**. The user works in Claude Code, from both Claude Desktop and VS Code. Each print project lives in its own folder on disk.

This is a hobby project. It will be **published on a public GitHub repo**, and **legal safety comes before convenience**: nobody should have grounds to sue (licences, site terms, trademarks). See `CLAUDE.md`, "Owning the code".

The reference case is the trident coin keychain in `../hello-3d-print`. It went through brief, functional options, reference images, a parametric model, a 3D viewer, design variants, measuring the real coin, a test piece, slicing, a 4-colour print, and recovering from printer faults. Lessons from it:

- Slicing took 38 rounds of remote-controlling the OrcaSlicer GUI, because the CLI can't resolve the AD5X system presets.
- The AD5X needs Orca's own package layout to see a file's colours and tools.
- The session lost context three times. Requirements survived only in memory notes.
- The viewer had to be debugged (`file://` loading, charset, animation stalls).
- `hasFilament: true` doesn't prove the filament reaches the nozzle (E0103 on channel 4).

## 2. Goals

1. **Guided conversation.** Claude asks the questions that change the outcome, at the stage where they matter. Anything already known (from the downloaded file, the printer's slots, `PROJECT.md`) is filled in and shown for confirmation instead of asked. PLA is the default material, but Claude confirms it.
2. **Three ways in, one pipeline.** An idea may lead to an exact match, a starting point, or nothing found (design from scratch). All three continue into the same view → check → optimize → test piece → slice → pre-print check → print → feedback.
3. **AD5X multi-colour printing works without the slicer's GUI.** We build the project 3MF, slice with the OrcaSlicer CLI, then repackage the result the way the AD5X expects, with correct tool and slot mapping.
4. **Search across model sites,** with a comparison page that ranks results by fit to the brief and shows each licence (remix allowed or not, NC) up front.
5. **Design helper:** parametric models (Python) and a reusable 3D viewer artifact with assembled / exploded / plate / section views, variants side by side, and colour → IFS slot mapping.
6. **Optimization step:** strength (in levels, each labelled by method) and print time and material (slicing real variants and comparing them).
7. **Feedback after printing:** print outcome **and design quality**, per part and per joint, linked to design parameters. Lessons are shared across projects and used to calibrate the strength check.
8. **Ownership:** borrow only from MIT, Apache or BSD sources, pin versions in `UPSTREAMS.md`, and review upstreams every two weeks.

## 3. Non-goals (for now)

- Our own slicer. OrcaSlicer CLI is the slicer. A slicer of our own, or Kiri:Moto, may come later.
- Printers other than the AD5X. Keep a printer interface in place, but implement only the AD5X.
- Resin printing, CNC, laser.
- Automatic or unattended printing. Every physical action is confirmed by the user.
- Commercial use of downloaded models.

## 4. Anti-goals (a failure even if it works)

- Anything that copies GPL/AGPL code, scrapes behind a login against a site's terms, or ships third-party models or vendor binaries in the repo.
- A physical action on the printer that the user didn't approve, or approved without understanding what it does. Claude **does** these actions itself whenever the API allows it (that's the goal, not an exception), but always recommends first, explains why, then acts on the user's OK (§7.1).
- Sending the user to the printer's screen for something Claude could do over the network.
- Asking the user something the file, the printer or `PROJECT.md` already answers.
- A "strength passes" result that doesn't say how it was computed or what it assumed.
- Secrets (serial number, check code, site tokens) in the repo, in logs or in chat output.
- A project whose state lives only in the conversation.

## 5. Constraints

- **Printer:** FlashForge AD5X, firmware 3.1.8, build volume 220×220×220 mm, nozzle 0.4 mm, IFS with 4 slots, nozzle ≤ 300 °C, bed ≤ 110 °C. LAN control:
  - TCP 8899 (`~M` G-code; one client holds control at a time)
  - HTTP 8898 (needs serial number + check code, and **LAN Only** mode)
  - camera on 8080

  There's no official API. Protocol details come from our own captures and from community docs (`flashforge-api-docs`, ideas only).
- **Host:** macOS. Claude needs the **Local Network** permission to reach the printer.
- **Slicer:** OrcaSlicer 2.5.1 installed by the user and called as a separate program. It's AGPL, so never bundle, link or copy it. Its CLI can't resolve AD5X system presets; it slices only a project 3MF that carries a flattened `Metadata/project_settings.config`.
- **AD5X package:**
  - Lists tool count 0 unless the `.gcode.3mf` follows Orca's own layout. Start from a GUI-made `.gcode.3mf` template, replace `plate_1.gcode`, its uppercase md5, `slice_info.config` (one element per line) and the PNGs, and keep model_settings, project_settings and file order.
  - The G-code needs a THUMBNAIL_BLOCK (a 140×110 PNG).
  - `/gcodeList` shows only the 10 newest files.
  - Multi-colour prints must pass `useMatlStation`, `gcodeToolCnt` and `materialMappings` (toolId 0-based → slotId 1-based); without them everything prints from slot 1.
- **Licences:** the project is MIT. Moving to AGPL needs the user's explicit approval. Dependencies must be MIT, Apache or BSD. **LGPL is allowed as an unmodified dependency installed from PyPI, never vendored or shipped** (user decision). This enables build123d on OpenCascade for parametric CAD and STEP export. GPL and AGPL stay banned, including in the dependency tree: check the full lockfile, not only direct dependencies.
- **Language:** Python ≥ 3.10, run with `uv` (inline script metadata or a `pyproject.toml`).

## 6. Approaches considered

| | Approach | Trade-off | Verdict |
| --- | --- | --- | --- |
| A | One big MCP server with every tool | One install; but heavy dependencies always load, slicing and FEA run into MCP call timeouts, and one bug can break printer control | rejected |
| **B** | **Small MCP servers for stateful connections, plus a Python CLI toolkit for heavy jobs, orchestrated by skills** | Printer control stays small and safe; long jobs run in the background; every step leaves files in the project folder; the toolkit also works without Claude. Costs: two kinds of component, slightly more setup | **chosen by the user** |
| C | Skills plus per-project scripts, and only the existing printer MCP | Fastest start; but no shared, tested toolkit, scripts get re-grown per project (`make_final_plate.py` was a one-off), and search has no structured tools | rejected |

Slicing: OrcaSlicer CLI now (user's decision). The other options were Kiri:Moto (MIT, unproven on the AD5X's multi-colour) or a slicer of our own (months of work, and bad G-code can damage the printer). Both are deferred.

## 7. Architecture (decided)

```
3d-print/                         ← the plugin repo (public, MIT)
  .claude-plugin/plugin.json
  .mcp.json                       ← registers the two MCP servers via ${CLAUDE_PLUGIN_ROOT}
  servers/ad5x/                   ← MCP: printer
  servers/models/                 ← MCP: model search and download
  toolkit/                        ← Python package + CLI "3dp"
  skills/<stage>/SKILL.md         ← the conversation, one skill per stage
  viewer/                         ← three.js artifact template
  docs/, UPSTREAMS.md, THIRD_PARTY_NOTICES.md, CLAUDE.md
```

### 7.1 MCP `ad5x`: the printer

It starts from `../hello-3d-print/ad5x_mcp.py` (which we wrote) and is extended.

- **Read-only tools, callable anytime:**
  - `printer_status`: TCP state and temperatures, plus HTTP `/detail`.
  - `list_files`.
  - `camera_snapshot`.
  - `ifs_slots`: each slot's `hasFilament`, colour and material.
  - `file_tools`: `gcodeToolCnt` and `gcodeToolDatas` for a stored file.
  - `preflight(file)`: the pre-print colour check from `hello-3d-print/CLAUDE.md`. It returns a table with a pass or fail per check. ~~The feed test of each needed slot~~ (removed 2026-12-02 at the user's request: no feed test before a print; `load_slot` is used only to recover a failed feed). Checking spool amounts by eye stays with the user.
- **Starting a print, no confirmation** (user decision 2026-12-07; stated in the tool descriptions):
  - `upload`: always stores the file under a new name (`<name>-MMDD-HHMM`, then `-2`, `-3` if taken). After a one-off hang on "uploading/unpacking file" the stored copy stayed broken and a new name fixed it; `/gcodeList` shows only 10 files, so a hidden copy can't be ruled out. Hangs caused by the slice (adaptive cubic infill with `infill_combination`, 2026-12-07) are caught at build time by `pipeline.hang_risks`.
  - `start_print(file, mapping)`: the mapping is required whenever the tool count is above 1.
  - `clear_plate`, when part of a print start.
- **Physical tools, each needing the user's confirmation** (stated in the tool description; skills ask first):
  - `pause`, `resume`, `cancel`
  - `set_temperature`, `home`, `light`
  - `clear_plate` outside a print start
  - `send_gcode`
- **Filament and station tools** (from the community protocol docs for AD5X firmware 1.2.1, in `/control`; **each must be verified on firmware 3.1.8 before we rely on it**):
  - `load_slot(slot)` / `unload_slot(slot)` / `cancel_load()`: `ms_cmd` with action 0, 1 or 2. Progress comes from `/detail` → `matlStationInfo` (`currentLoadSlot`, `stateAction`, `stateStep`; step 6 means complete). The tool waits and reports each step.
  - `set_slot(slot, material, colour)`: `msConfig_cmd`. The firmware doesn't validate, so we check against its 24 known colours and supported material types.
  - `extrude(mm)`: `extrudeCtrl_cmd`.
  - Homing, leveling (`calibration_cmd`), clear plate (`stateCtrl_cmd` `setClearPlatform`). The `/printGcode` options `levelingBeforePrint`, `flowCalibration` and `firstLayerInspection`.

#### Guided physical actions (the user is new to 3D printing)

Claude does the printer work itself whenever the API allows. The user only does what needs hands: putting a spool on, cutting and inserting the filament tip, removing a print, cleaning the plate. Every physical action follows the same pattern:

1. **Recommend and explain:** what Claude suggests, why, what will happen, how long it takes, and any risk. For example: "Slot 4 needs a feed test, because last time it showed filament but timed out (E0103). I'll heat the nozzle to 220 °C and load slot 4. About 2 min. Watch the nozzle: white should come out."
2. **One clear confirmation.** Then Claude acts.
3. **Watch and verify:** follow the progress fields, take a camera snapshot to check (for example, that filament came out, or that the plate is empty), and report the result in plain words.
4. **If it fails:** explain what it means and what to do next, from a recovery playbook. For example, a feed timeout means checking the tube for leftover filament, with steps.

Confirmation levels:

| Level | Examples | Confirmation |
| --- | --- | --- |
| Read-only | status, slots, camera, file list | none |
| Routine | light, load or unload a slot, set slot info, short extrude, home | one line per action. A batch of related actions (e.g. "feed-test slots 1–4") can be approved together |
| High impact | start print, cancel print, clear plate, leveling, heating outside a load | an explicit confirmation showing a summary (file, mapping, time, grams). Clear plate also needs the user to confirm the plate is physically empty (camera snapshot shown) |

The skills **teach as they go**: one short sentence on why a step matters ("leveling before a first print on a new plate prevents the first layer from failing"). A **"recommended" answer is always marked**, so the user can simply accept it.

- **Config:** `~/.config/3d-print/printer.env` (`AD5X_HOST`, `AD5X_SERIAL`, `AD5X_CHECK_CODE`), overridden by env vars. Never inside a project folder or the repo.
- **Errors map to actionable messages:**
  - "No route to host" → Local Network permission.
  - "Control failed" → another client is connected.
  - An API error → LAN Only mode or credentials.
- Whether to depend on `flashforge-python-api` (MIT, 1.6.0) or port the needed pieces is the builder's call. Record it in `UPSTREAMS.md`.

### 7.2 MCP `models`: search and download

- `search(query, sites?, limit?)` returns a normalized list: site, id, title, author, URL, thumbnail, licence, remix allowed, NC, downloads or likes, a print-profile flag, and file types. Duplicates across sites are removed by title, author and image similarity (best effort).
- `details(site, id)` returns the description, images, files and the licence text.
- **Thingiverse:** official API with the user's app token (`THINGIVERSE_TOKEN`). Search and download are automatic.
- **MakerWorld and Printables:** public, logged-out search and detail pages only. **No automated download.** `open_for_download` returns the URL for the user to open, and `pick_up_download(project, since)` finds the new file in `~/Downloads` and moves it into the project's `source/`.
- Each site sits behind an adapter interface, so a site can be disabled if its terms or endpoints change.
- **Before building any site adapter, check that site's Terms of Service and robots.txt**, and record the result in `docs/sites.md`. If a site forbids even logged-out automated search, drop its adapter.

#### Source registry and ranking (user request)

A remembered, ranked list of model **sources**, kept in `~/.config/3d-print/sources.json` with a readable summary in `sources.md`. It's shared across all projects. Each entry holds:

- `id`, `name`, `url`, `kind` (`site`, `designer`, or `collection`, e.g. a designer's profile page or a curated list)
- `access`: `api` (has an adapter with automatic search and download), `public-search` (adapter, search only, download by the user), or `link-only` (no adapter: searched through web search restricted to that domain, or opened for the user)
- `tos`: checked date and result
- `added_by`: `builtin` or `user`
- `score` (0–5), `uses`, `picked`, `printed_ok`, `printed_bad`
- `notes`, e.g. "good parametric models", "files often need repair", "many NC licences"
- `last_used`

Behaviour:
- **Searching uses the registry.** `search` queries sources in order of score. Results carry their source's score, and the comparison page shows it. Results from a high-ranked source rank somewhat higher, but fit to the brief still comes first.
- **The user can add their own sources** ("add Cults3D", "remember this designer") with `models.add_source(url, kind, notes)`. A new site starts as `link-only` until we check its terms and, if they allow it, build an adapter. Designers and collections can also be added as sources.
- **Ranking updates from real outcomes** (the `feedback` skill):
  - picking a model from a source counts toward its score;
  - a good print and a good design-feedback result count more;
  - a bad print, a broken mesh, or a misleading licence counts against it.
  
  The user can also set a score or note directly. Each change is logged with a one-line reason, so the ranking can be explained.
- **Built-in starting entries:** Thingiverse (`api`), MakerWorld and Printables (`public-search`), with neutral scores. The user's ranking takes over from there.

### 7.3 CLI toolkit `3dp`

A Python package, run as `uv run 3dp <cmd>`. Every command:

- reads and writes inside a project folder;
- prints a JSON result (`ok`, outputs, warnings, `method`, `assumptions[]`);
- exits non-zero with an actionable message on failure.

| Command | Does |
| --- | --- |
| `3dp init <dir>` | Create the project layout and a `PROJECT.md` skeleton |
| `3dp inspect <file>` | Mesh stats, bounding box, bed fit (220³), manifold/repair report, parts. For a 3MF, also its filaments, colours and settings |
| `3dp check <file>` | Printability rules: min wall ≥ 0.8 mm, overhangs > 45°, thin features, first-layer contact area |
| `3dp strength <model> --load …` | Level 1 rules and snap-fit strain; level 2 closed-form beams and hooks; level 3 linear FEA (scikit-fem) with a Z-direction knockdown per material; `best_orientation`. The result carries a method label, assumptions and a safety factor |
| `3dp project <parts…> --colours … --settings …` | Build an Orca project 3MF: one object, one part per colour, extruder per part, flattened project settings from the AD5X template, flush matrix |
| `3dp slice <project.3mf>` | Run the OrcaSlicer CLI and capture `plate_1.gcode`, time and grams |
| `3dp variants <project.3mf> --grid …` | Slice a set of variants (layer height, walls, infill, orientation, flush or purge options) in parallel and output a comparison table |
| `3dp package <gcode> --template …` | Wrap into an AD5X-compatible `.gcode.3mf`: md5, `slice_info`, thumbnails, THUMBNAIL_BLOCK |
| `3dp view <dir>` | Build the viewer data (`models.js`) for the viewer artifact |
| `3dp log` | Append print and design feedback to the project log and the global lessons file |

**The AD5X template is never shipped in the repo** (my call, following "legal safety first"). A GUI-made `.gcode.3mf` carries Orca's and FlashForge's preset values and start G-code, which come from AGPL resources. Instead, `3dp setup` builds the template **on the user's machine**: from a `.gcode.3mf` the user slices once in their own OrcaSlicer GUI (one per material, PLA at 0.20 mm first). It extracts the flattened settings and keeps both in `~/.config/3d-print/templates/<material>/`. The repo's tests use small fixtures we write ourselves, with synthetic settings, never a vendor file.

Settings that vary (layer height, walls, infill, flush volumes) are edits on top of that flattened template. **The first task of stage 1 is a spike** proving that an edited template still slices and that the AD5X still reports the right tool count. Evidence so far: in the trident session, CLI-made `plate_1.gcode` wrapped by `make_final_plate.py` printed as 4 colours up to the first tool change, but the slicer's own `.3mf` export fails ("Project export … failed"), so we always package it ourselves.

### 7.4 Skills: the conversation

One skill per stage, plus a router. Each reads `PROJECT.md` first and writes back to it.

| Skill | Role |
| --- | --- |
| `print-project` | Entry point and router. Starts or resumes a project: reads `PROJECT.md`, says where things stand, suggests the next stage |
| `brief` | Turns the idea into a brief: purpose, environment (sun or car heat, water, food), loads, mechanisms, real measurements, must-haves, anti-goals, colours, material (PLA by default, confirmed) |
| `find-model` | Searches, builds the comparison artifact, records the choice (with licence and author) |
| `design` | Parametric design or light edits, variants, the viewer artifact, design rules |
| `optimize` | Strength levels and time/material variants. Presents trade-off tables and records the decision |
| `prep-print` | Project 3MF → slice → package, the pre-print questions (plate, glue, test piece first?, will you be home?), `preflight`, then upload and start with the mapping (after confirmation) |
| `print-watch` | Status, camera, pause or resume, recovery playbooks (material run out, E0103 feed timeout, a held control session) |
| `feedback` | After the print: outcome plus design quality per part and per joint, linked to parameters. Updates the lessons file and the strength calibration |
| `upstream-review` | The bi-weekly upstream comparison described in `CLAUDE.md` |

Question timing follows §2.1. Material and colour questions are pre-filled from the 3MF or the IFS slots whenever they're known.

### 7.5 Viewer

A three.js artifact page template, generalized from `hello-3d-print/keychain/index.html`:

- STL/3MF parts with a colour per part;
- assembled / exploded / plate (on a 220 mm bed grid) / section cuts with capped faces;
- variant switcher;
- legend mapping colours to IFS slots;
- dimensions panel;
- light and dark themes;
- RTL-capable (the user often works in Hebrew).

Requirements: time-based animation, `meta charset`, and no `file://` assumptions.

**Where it's shown (my call):** a claude.ai Artifact published with the Artifact tool, which works in Claude Code in both Claude Desktop and VS Code. Artifacts are **private by default**. A page holding a downloaded third-party model is never shared publicly; that's personal use, which NC licences allow. A page for our own designs can be shared. Mesh data is embedded and decimated to stay under 16 MB, and libraries load only from allowed CDNs (three.js from jsdelivr, as in the trident viewer). A self-contained copy is also saved in `preview/`, served over localhost, so it works offline. An in-chat MCP App viewer is a possible later addition, not part of this plan. The **model comparison page** from `find-model` is also an artifact, built from a second template.

### 7.6 Project folder (per print project)

```
<projects root>/<project>/
  PROJECT.md   brief, decisions, chosen model + licence + author + URL, parameters, status, next step
  source/      downloaded or designed files (design script, STL/3MF/STEP)
  preview/     viewer page + screenshots
  print/       project.3mf, sliced .gcode.3mf, variants table, slot mapping
  log.md       print and design feedback, newest first
```

Global state lives in `~/.config/3d-print/`:

- `printer.env`
- `lessons.md`: design lessons across projects, e.g. "barb 0.45 mm in PLA locks well"
- `calibration.json`: strength knockdown factors, adjusted by feedback
- `sources.json` and `sources.md`: the ranked model-source registry (§7.2)

### 7.7 Materials (my call)

Stage 1 supports **PLA only**, which is what is loaded in all four IFS slots today. When the brief points to another material (heat → PETG/ASA, flexible → TPU), the skill says so, explains why, and asks the user to make that material's template once with `3dp setup --material <name>`. Until that template exists, it doesn't slice for that material.

## 8. Build order

1. **Printer and slicing.**
   - **Protocol spike first.** Probe each `/control` command read-only where possible, then try `load_slot` on one slot with the user watching, on firmware 3.1.8. Record what works in `docs/ad5x-protocol.md`.
   - Then: MCP `ad5x`, plus `3dp init/inspect/project/slice/package`, plus the skills `print-project`, `prep-print` and `print-watch`. Acceptance: re-slice and print the trident's 4-colour file from the CLI, with the right tool count and slot mapping and no GUI.
2. **Design, viewer and optimization:** `design`, `optimize`, `3dp check/strength/variants/view`, the viewer template. Acceptance: the trident runs through the viewer and a `variants` table.
3. **Search and download:** MCP `models` (Thingiverse first, after the site-terms check), the source registry and `add_source`, `find-model`, the comparison artifact.
4. **Feedback and lessons:** `feedback`, `3dp log`, calibration. Plus `upstream-review` and its schedule.
5. Migrate `hello-3d-print` (the trident) into the new project layout as the first real project.

## 9. Left to the builder

- Module layout inside `toolkit/`, the test framework, and CI.
- Whether `ad5x` depends on `flashforge-python-api` or ports it (record it in `UPSTREAMS.md` either way).
- Exact JSON schemas of the CLI results and the MCP tool results.
- Dedup heuristics for search results.
- FEA meshing choice (it must use permissive licences: check pytetwild, gmsh and TetGen licences before using them).
- Viewer internals.
