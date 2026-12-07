# Improvements: in-editor integration, Hebrew UI, learning loop, kids' English

Status: **draft**. The user will come back to fill in missing parts and decide how to continue (2026-11-26). Collected from the first real printing session (2026-11-25/26), the user's requests during it, and what the hardware taught us. Builds on `2026-11-25-3d-print-plugin-design.md`.

## Why

The first real prints worked, but the user wants:

- the experience to live **inside VS Code** (and Claude Desktop), not spread across browser tabs and terminal text;
- everything shown **in Hebrew**;
- **printing time to be useful time**: a 9-year-old learns English while the printer works;
- the plugin to **get better from every print**, with what we learn kept in one place and, with permission, shared publicly.

## Standing user preferences (apply to everything below)

| # | Preference | Source |
| --- | --- | --- |
| P1 | Reply in **Hebrew**. Every UI (panes, bands, cards, viewer pages) is Hebrew-first and RTL (`dir="rtl"`, `lang="he"`), with numbers and units kept readable. Code, commands, commits and repo docs stay English. **Chat replies must right-align**: the VS Code chat sets each line's direction from its first strong letter, so every line, bullet and heading starts with a Hebrew word, or with an RLM mark (U+200F) when it must start with Latin text, a number or code; avoid tables in Hebrew replies. | 2026-11-26 |
| P2 | **No technical steps for the user.** Claude does templates, slicing and settings, and only shows the result (preview, time, filament) for approval. The user never operates OrcaSlicer. | 2026-11-25 |
| P3 | **Novice-guided physical actions:** recommend and explain, one clear OK, act, verify, report. The user does only hands-on work. | 2026-11-25 |
| P4 | ~~Filament test before every print~~ **Replaced 2026-12-02: fast path to a print.** No feed test and no pre-print question list. After the viewer, one "ready to print" message (plate empty and clean, plus reminders only when they apply) and one OK for upload, clear plate and start. No reassurance padding. **Changed again 2026-12-07: no print OK.** After the size choice Claude builds, uploads, clears the plate and starts, then reports; it waits only for a busy printer, something seen on the plate, or glue. | 2026-11-26, changed 2026-12-02 and 2026-12-07 |
| P5 | **Every print gets a 3D viewer** with free scaling (uniform or per-axis) and fit-to-bed, shown before slicing and again with the exact estimate before printing. | 2026-11-25 (built: plugin 0.2.0) |
| P6 | Projects live under one **projects folder** (`PROJECTS_DIR`, default `~/Documents/3d-print-projects`), in sub-folders such as `harry-potter/sorting-hat`. | 2026-11-25 (built: 0.1.1) |
| P8 | **Language by context:** English while developing this repo (code, specs, plans). Hebrew (P1) in print projects and in the UI. Each project records who uses it under **People** in `PROJECT.md`. Personal settings live in the local `~/.config/3d-print/user.md`; the public plugin stays language-neutral and holds no personal data. | 2026-11-26 |
| P9 | **Local install always current:** the plugin is installed at user scope, and after every feature `scripts/update-local-install.sh` bumps the version and updates the install. | 2026-11-26 |
| P7 | **Legal safety first**: MIT repo, licence policy in `CLAUDE.md`, model licences recorded, nothing third-party in the repo. | 2026-11-25 |

## R1. Print workspace inside the editor (mod)

**Status: built 2026-12-02**, with changes. See `2026-12-02-print-pane-design.md`, which supersedes the details below.

Shipped **inside the `3d-print` plugin** as a hooks module, so installing the plugin installs it. Must work in VS Code; Claude Desktop and the terminal get the same content with their richer elements where available.

**R1.1 Print pane** (`$.ui.open`, beside the chat; title "הדפסה"):

- **Stage tracker:** רעיון → מודל → גודל → חיתוך → מוכן להדפסה → הדפסה → משוב, with the current stage highlighted, read from `PROJECT.md`.
- **3D preview:** VS Code mods have `Svg` but no WebGL/`Client`, so render a shaded projection of the simplified mesh as SVG, with rotate buttons (±45°, top view) and a "צפייה מלאה" link to the interactive viewer (P5). Desktop may use `Client` for real WebGL later.
- **Filament slots:** four swatches (colour, material, has-filament), the active slot marked, and the slot each tool is mapped to.
- **Print status:** progress bar, layer N/M, time left, nozzle and bed temperature, errors in red with the recovery hint.
- **Actions:** buttons only for read-only or routine things, such as refresh and the light. Physical high-impact actions (start, cancel, clear plate, upload) stay in the chat with their explicit OK (P3).

**R1.2 Band above the prompt** during a print: `🖨️ <project> · <colour swatch> · שכבה 30/123 · 41% · עוד ~9 דק׳`, gone when idle. A toast on first layer, completion and error.

**R1.3 Cards on tool rows:** `ifs_slots` as colour swatches, `preflight` as a ✅/❌ card, `load_slot` as a step timeline (1→2→3→6), and the build result as time and grams plus a thumbnail.

**R1.4 Data source:** the mod polls read-only printer state through a toolkit command (new `3dp status --json`: `/detail` plus the slots, secrets redacted) every 10 s while printing and every 60 s when idle. It never sends printer commands itself.

**R1.5 Tab when reasonable:** the full interactive viewer (artifact or local HTML) can open in a separate tab or window. The pane stays the main view.

## R2. Kids' English while printing (mod)

**R2.1** A pane "English כיף" for learners, typically Hebrew-speaking children of about 9 to 12, **possibly several per household**. It starts with **"who is playing?"**. Each learner picks a nickname (no real names are stored) and has their own profile and level. It opens (or offers itself) when a print starts, and closes or pauses when the print needs the user.

**R2.2** Short, playful activities: picture and word matching, listen and choose (TTS where available), build a sentence, simple spelling, mini-stories. Hebrew instructions, English practice. Topics: animals, colours, numbers, family, food, school, hobbies, and the current print's theme ("Sorting Hat", "hat", "magic").

**R2.3 Learner profile, remembered across sessions:**

- **knows:** words and patterns answered correctly several times;
- **practising:** recent mistakes, brought back with spaced repetition;
- **likes:** favourite topics and activity types;
- **level:** from a short, fun placement quiz in the first session;
- **interests:** at the start of each project or session, ask whoever is using it, playfully, what they like (hobbies, books, shows, games) and what they're doing now, and theme the activities with that;
- **observed motivation:** **never asked**. It's inferred from behaviour: time on each activity, completion versus skipping, retries, answer speed, streaks, and which topics and activity types keep them engaged. The pane adapts to it, for example by offering more of what holds attention.

**R2.4** Content is generated with Claude (`$.model`), short, age-appropriate, encouraging, never shaming, with rewards (stars or streaks).

**R2.5 Privacy:** the profile is stored only on this computer (`~/.config/3d-print/learner/`, or the mod's `$.store`). It is **never** written to the repo, project folders, GitHub, logs or shared stats.

**R2.6** Possibly a separate plugin or mod, since it's useful beyond printing; it hooks into print start and end. Decide at planning.

## R3. Central learning loop (local)

**R3.1 One central folder** for all projects: `~/Documents/3d-print-projects/_learning/`, visible on the computer and outside any repo.

- `lessons.md`: what we learned, in plain words, newest first.
- `issues.jsonl`: one record per event, with date, project, plugin version, firmware, category (filament / slicing / packaging / mapping / adhesion / design / plugin-bug / UX), severity, what happened, root cause, fix, status (open / fixed / workaround), and links (commit, project log line).

**R3.2 Automatic capture:** every print feedback (design quality, strength, assembly), every printer error, every cancelled print and every plugin bug found during use adds a record. The skills write it, and the user is never asked to fill a form.

**R3.3 Statistics:** a small summary of the most common categories, repeat issues and fix rate, shown in the pane and in `lessons.md`. It is the improvement plan: open items become plugin tasks.

**R3.4** Skills read `lessons.md` before slicing and printing, so the next print benefits. This extends the design's `lessons.md` and `calibration.json`.

## R4. Sharing with GitHub (opt-in)

**R4.1** Nothing leaves the computer without an explicit "yes" for each share.

**R4.2** What is shared is an **anonymised summary**: no paths, IPs, serials, names, child data or model files; only category, firmware, plugin version, symptom, cause and fix.

**R4.3** Target: GitHub Issues on the public plugin repo (once it exists). One issue per distinct problem, with labels by category. A recurrence adds a count or comment to the existing issue instead of a new one, so labels and counts give the "most common" statistics without flooding.

**R4.4** To decide at planning: issues versus GitHub Discussions versus a periodic `docs/field-reports.md` PR. The leaning is issues, for deduplication and labels.

## R5. Findings from the real runs (fix or keep)

| # | Finding | State |
| --- | --- | --- |
| F1 | One-colour IFS print needs `useMatlStation=true` (false printed with no filament) | fixed de32afd |
| F2 | Printer lists an uploaded file only after a moment | fixed 0de62c1 (upload waits) |
| F3 | Load takes 128–161 s; the old 180 s timeout was too tight | fixed (300 s) |
| F4 | `currentLoadSlot` shows the previous slot during warm-up and switches when layer 1 starts | documented bc46043; the pane must not alarm on it |
| F5 | Estimates miss the warm-up (bed heat, optional leveling, filament load): about 7 min without leveling, about 9 min with | **todo**: show "total incl. warm-up" |
| F6 | The printer forgets the loaded slot after power-off | documented; `start_print` with a mapping feeds the slot itself |
| F7 | A physically stuck filament can't be detected by sensors (`hasFilament` true) | P4: the user confirms by eye; no camera on this unit |
| F8 | The package thumbnail is a flat silhouette | **todo**: shaded preview (as in R1.1) |
| F9 | "Cleaning" stray triangles opened a hole in a rim; Orca then reported "empty first layer" | skill updated; **todo**: `3dp inspect` reports such faces instead of inviting removal |
| F10 | No template, and the user won't use Orca | skill: discover existing GUI exports on disk; **todo**: build a template without the GUI |
| F11 | The camera is optional (absent here) | skills must not depend on `camera_snapshot` |
| F12 | Remaining protocol verdicts (unload, cancel load, extrude, home, G29, clear plate) | **todo** (`docs/ad5x-protocol.md`) |
| F13 | MakerWorld blocks automated reading (403); the 3MF metadata holds title, designer and licence | **todo**: read licence and author from 3MF metadata automatically |
| F14 | VHS demo GIF still not rendered (needs the user's OK for `brew install vhs`) | open |

## R6. Spec-driven print projects

**Why:** a project should be resumable from its files alone, not by digging through an old chat session.

**R6.1** Every project has a **`SPEC.md`**: the source of truth for *what* we want and why. `PROJECT.md` stays the *state* (status, files, next step), and `log.md` the dated history.

**R6.2** `SPEC.md` sections: **Goal** (what and why, in the user's words), **People** (roles only; personal details in `_private/`), **Requirements** (size, colours, material, function, strength, look), **Constraints** (printer, time, budget, licence), **Model** (chosen source, licence, author, URL, or "design from scratch"), **Acceptance** (how we'll know it came out right), **Decisions** (date, decision, reason), **Open questions**.

**R6.3** The conversation ends in the spec: when the user describes what they want, the skill drafts or updates `SPEC.md`, shows the change in plain words, and confirms. Every later decision (size, colour, material, layer height, a redesign) is added to **Decisions** in the same turn.

**R6.4** Resuming (a new session, or "נמשיך") starts by reading `SPEC.md`, then `PROJECT.md`. Re-running a project (print it again, in another colour) works from the spec alone.

**R6.5** `PROJECT.md` loses its Decisions section (now in the spec). Its Brief becomes a one-line summary that points to `SPEC.md`. Existing projects keep their files; `init` never overwrites.

## R7. Setup skill: the project environment

**R7.1** A skill **`print-setup`** prepares (and later repairs or upgrades) the environment for print projects. It is safe to rerun at any time and evolves with the plugin.

**R7.2** It checks, reporting in the user's language with a plain fix for each item: the projects folder, the printer config (`printer.env` key names only, never values), OrcaSlicer, the slicing templates per material (finding an existing GUI export on disk when one is missing, P2), the local user profile `~/.config/3d-print/user.md` (preferred language, household roles), the `_private/` git-ignore, and the plugin version.

**R7.3** It writes the **projects folder's `CLAUDE.md`**: a managed block between markers (`<!-- 3d-print:begin vN -->` … `<!-- 3d-print:end -->`) with how to work in print projects (skills, spec-driven flow, physical-action rules, the fast path to a print, viewer, privacy, language from `user.md`). Text outside the markers is the user's and is never touched. Rerunning replaces the block with the current plugin's version, which is how it evolves.

**R7.4** `3dp init` gives each project its own small `CLAUDE.md` (managed block: read `SPEC.md` then `PROJECT.md`, use the plugin's skills) plus `SPEC.md`. Claude Code also loads the projects folder's `CLAUDE.md` as a parent, so opening a single project folder in VS Code still gets the shared rules.

**R7.5** Backed by a toolkit command, `3dp env` (`--check` reports only), so the checks are testable and the skill stays short.

## Parked work (not dropped)

- Medusa coin (sliced, viewer published) and the TwinFlow lace lock (waiting for download) are on hold by the user's choice (2026-11-26).
- Original Stages 2–5 (model search and source ranking, design helper, optimisation, feedback) from the first design.

## Open questions for the user

1. ~~Learner names~~: decided 2026-11-26. No names are stored; ask each project's user what they like, and observe engagement.
2. Approval of this spec and of the order: R1 → R3 → R2 → R4. (R6 and R7 were requested directly on 2026-11-27 and are built first.)

## Acceptance (per part)

- **R1:** during a real print, the VS Code pane and band update on their own, the slots and stage are correct, and no physical action can be triggered from the pane.
- **R2:** a print start offers the English pane; a session of activities updates the profile; the next session resumes what needs practice; no child data exists outside `~/.config/3d-print/`.
- **R3:** a cancelled print and a post-print feedback each add an `issues.jsonl` record and a `lessons.md` line without the user filling anything in; the stats show counts by category.
- **R4:** a share shows the exact anonymised text first, posts only after "yes", and a repeat problem updates the existing issue.
