---
name: print-setup
description: This skill should be used when the user wants to set up, check, repair or upgrade the 3D printing environment, e.g. "set up 3d printing", "3d print setup", "prepare the project environment", "check my printer setup", "is everything ready to print", "update the project setup", or in Hebrew "הגדרת סביבת הדפסה", "תכין את סביבת הפרויקטים", "תבדוק שהכל מוכן להדפסה". Also use it once after installing or updating the 3d-print plugin. It checks the printer config, OrcaSlicer, slicing templates and the user profile, and writes the projects folder's CLAUDE.md and .gitignore. Safe to rerun; it evolves with the plugin.
---

# print-setup: the environment for print projects

Prepare everything print projects need, and keep it current. Rerunning is always safe: it reports, fixes what's missing, and refreshes the managed instructions to this plugin version without touching the user's own text.

## Ground rules

- **Language:** reply in Hebrew, right to left, unless the user asks for another language or `~/.config/3d-print/user.md` names one. Hebrew must read fully right to left: start every line, bullet and heading with a real Hebrew word, and put Latin text, numbers, code, paths and URLs mid-sentence. Never write direction marks (RLM, U+200F) in any form: the chat shows them as raw text such as `\u200F`. No tables. Keep file names, commands and error codes unchanged.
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

- **projects folder / private areas ignored / projects CLAUDE.md / plugin enabled here:** run `3dp env --projects`. It creates the projects folder (`PROJECTS_DIR`, default `~/Documents/3d-print-projects`), its `.gitignore` (every `_private/` ignored), the managed block in its `CLAUDE.md`, and turns the plugin on there and in every project folder (`.claude/settings.json`). Say in one line what it wrote.
- **The plugin is per folder:** it loads only where a folder's own `.claude/settings.json` turns it on; Claude never reads a parent folder's. Never install or enable it at user scope. Tell the user in one line: open Claude in the projects folder or a project inside it to print; a new folder made by hand needs `install the 3d print plugin here` (the user-level `install-3d-print` skill) once.
- **printer config:** if `printer.env` is missing or incomplete, explain where each value is on the printer (Settings → Network for the IP and LAN Only mode with its check code; Settings → About for the serial). Write the file yourself only from values the user gives, at `~/.config/3d-print/printer.env` with mode 600, and never echo them back. Then a read-only `printer_status` confirms it works.
- **OrcaSlicer:** if missing, tell the user it's a free app to install once from orcaslicer.com (they never need to open it). Recheck after.
- **SolidCraft:** the design tool (`print-design` drives it live). If missing, give the user https://solidcraft.io to install it once, and say it's needed for designing our own parts, not for printing downloaded models. Recheck after. Once installed, ask the user to turn on SolidCraft › Preferences › Assistant › **Let AI agents connect**, so Claude drives the open window.
- **slicing templates:** never send the user to OrcaSlicer. Look for an existing export (`mdfind -name .gcode.3mf`, prefer a single-colour PLA AD5X file the printer has accepted, i.e. listed by `list_files`) and run `3dp setup --from "<file>" --material PLA`. Only if none exists, explain in one sentence what's missing and ask how to proceed.
- **user profile:** ask two things, each with a recommended answer: the preferred language for replies and screens, and who uses the projects (roles such as "parent" or "child learner"; no real names needed). Write `~/.config/3d-print/user.md` (mode 600) with `## Language`, `## Household` and `## Per project` sections. Recommend Hebrew as the language. Write the rule as: always answer in that language, whatever language the user writes in, unless they ask to switch. For a right-to-left language, include the formatting rule: start every line, bullet and heading with a real word in that language, put Latin text, numbers, code and URLs mid-sentence, never write direction marks (RLM, U+200F) in any form, and avoid tables.

## Step 2b: the הדפסה app (phone, second screen, Claude desktop)

The app shows the print pane's state anywhere: installed from Claude desktop on the Mac it reads the printer and saves a snapshot; opened in a browser or the Claude phone app it shows that snapshot, live. It is view-only.

1. Run `3dp app where`. If `url` is set and `stale` is false, skip to 3.
2. Publish `${CLAUDE_PLUGIN_ROOT}/app/index.html` and `logic.js` with `publish_files` (title "הדפסה", icon "printer"; if the files have more than one hard link, copy them to a scratch folder first). For an existing app (`slug` set) pass `slug` and `base_version` from `list_files`. Then `declare_capabilities` with exactly `{"db": {"rules": [{"path": "print", "read": "owner", "write": "owner"}]}, "desktop": {}}`, then `3dp app set --slug <slug> --url <url>`.
3. Give the user the URL with two lines: in Claude desktop open it and choose **Install as app** (then **התחל לעדכן** once); open the same link in the Claude phone app to watch a print. The pane's **↗ אפליקציה** button opens it too.

## Step 3: confirm and record

Run `3dp env --check` again. When `ready` is true, say so in one line and suggest the next step: "start a print project" (`print-project`). Otherwise list what's still open and why.

## Upgrading

After the plugin is updated, run this skill again: `3dp env --projects` replaces the managed block in the projects folder's `CLAUDE.md` with the new version and refreshes every project's own `CLAUDE.md` block and plugin setting, never overwriting the user's files. For an existing project that lacks newer files (for example `SPEC.md`), `3dp init "<project>"` adds them.
