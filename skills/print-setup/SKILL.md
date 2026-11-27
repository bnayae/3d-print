---
name: print-setup
description: This skill should be used when the user wants to set up, check, repair or upgrade the 3D printing environment, e.g. "set up 3d printing", "3d print setup", "prepare the project environment", "check my printer setup", "is everything ready to print", "update the project setup", or in Hebrew "הגדרת סביבת הדפסה", "תכין את סביבת הפרויקטים", "תבדוק שהכל מוכן להדפסה". Also use it once after installing or updating the 3d-print plugin. It checks the printer config, OrcaSlicer, slicing templates and the user profile, and writes the projects folder's CLAUDE.md and .gitignore. Safe to rerun; it evolves with the plugin.
---

# print-setup: the environment for print projects

Prepare everything print projects need, and keep it current. Rerunning is always safe: it reports, fixes what's missing, and refreshes the managed instructions to this plugin version without touching the user's own text.

## Ground rules

- **Language:** read `~/.config/3d-print/user.md` if it exists and answer in its language and formatting. If it doesn't exist, answer in the language the user writes in, and create it in Step 3.
- **No technical steps for the user** (P2): run every command yourself. Ask only for what only the user can know or do (the printer's IP, serial number and check code, preferred language, who uses the projects).
- **Never print or log secret values.** Report `printer.env` by key names only.

## Running the toolkit

```bash
uv run --project "${CLAUDE_PLUGIN_ROOT}/toolkit" 3dp env --check   # report only
uv run --project "${CLAUDE_PLUGIN_ROOT}/toolkit" 3dp env           # report and write managed files
```

The JSON `outputs` has `checks` (`name`, `ok`, `detail`, `fix`), `written` (files created or updated) and `ready`.

## Step 1: check

Run `3dp env --check` and show the result as a short list in plain words (✅ / ❌ per item, one line each), then fix the ❌ items in this order.

## Step 2: fix what's missing

- **projects folder / private areas ignored / projects CLAUDE.md:** run `3dp env`. It creates the projects folder (`PROJECTS_DIR`, default `~/Documents/3d-print-projects`), its `.gitignore` (every `_private/` ignored) and the managed block in its `CLAUDE.md`. Say in one line what it wrote.
- **printer config:** if `printer.env` is missing or incomplete, explain where each value is on the printer (Settings → Network for the IP and LAN Only mode with its check code; Settings → About for the serial). Write the file yourself only from values the user gives, at `~/.config/3d-print/printer.env` with mode 600, and never echo them back. Then a read-only `printer_status` confirms it works.
- **OrcaSlicer:** if missing, tell the user it's a free app to install once from orcaslicer.com (they never need to open it). Recheck after.
- **slicing templates:** never send the user to OrcaSlicer. Look for an existing export (`mdfind -name .gcode.3mf`, prefer a single-colour PLA AD5X file the printer has accepted, i.e. listed by `list_files`) and run `3dp setup --from "<file>" --material PLA`. Only if none exists, explain in one sentence what's missing and ask how to proceed.
- **user profile:** ask two things, each with a recommended answer: the preferred language for replies and screens, and who uses the projects (roles such as "parent" or "child learner"; no real names needed). Write `~/.config/3d-print/user.md` (mode 600) with `## Language`, `## Household` and `## Per project` sections. For a right-to-left language, include the formatting rule: start every line with a word in that language, or an RLM mark (U+200F) before Latin text, numbers or code, and avoid tables.

## Step 3: confirm and record

Run `3dp env --check` again. When `ready` is true, say so in one line and suggest the next step: "start a print project" (`print-project`). Otherwise list what's still open and why.

## Upgrading

After the plugin is updated, run this skill again: `3dp env` replaces the managed block in the projects folder's `CLAUDE.md` with the new version. For existing projects, `3dp init "<project>"` adds any new files (for example `SPEC.md`) and refreshes the project's own `CLAUDE.md` block, never overwriting the user's files.
