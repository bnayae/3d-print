---
name: install-3d-print
description: This skill should be used when the user asks to "install the 3d print plugin here", "add 3d-print to this folder", "set up this folder for 3D printing", "update the 3d print plugin here", "I don't see the 3d-print plugin / print commands here", or says the same in Hebrew ("תתקין את תוסף ההדפסה כאן", "תעדכן את תוסף ההדפסה", "אני לא רואה את הפלאגין"). Installs or updates the 3d-print plugin in one folder (by default the folder Claude is working in) so new Claude sessions started there load it.
---

# Install the 3d-print plugin into a folder

The 3d-print plugin is installed per folder, never for the user's whole account. A folder has
it when its own `.claude/settings.json` turns it on; Claude never reads a parent folder's, so a
new folder, even one inside `~/Documents/3d-print-projects`, starts without it. This skill sets up
one folder with the native command (`claude plugin install 3d-print@3d-print --scope project`,
the same as `/plugin` → install for this project), or updates it.

## Steps

1. **Pick the target folder.** Use the folder the user names; otherwise the current working
   directory. Stop and ask when the target is:
   - outside `~/Documents/3d-print-projects`: the shared print rules live in that folder's
     `CLAUDE.md`, so confirm the user really wants the plugin elsewhere;
   - the plugin's own repo (the folder with `.claude-plugin/`): it stays off there; the working
     copy is tested with `claude --plugin-dir .`;
   - a grouping folder that holds several projects: ask which project folder (a new subfolder is
     fine; the script creates it).
2. **Run the installer** (add `--update` when the user asks to update, or wants the newest version):

   ```bash
   bash ~/.claude/skills/install-3d-print/scripts/install-here.sh [--update] "<target folder>"
   ```

   It installs the plugin for that folder (or updates it), prints the version there, then starts a
   fresh Claude session in the folder to check the plugin loads.
3. **Read the result.**
   - `Plugin loads in a new session there: yes`: done.
   - Exit 4, `Marketplace unknown`: ask the user where the plugin comes from (the cloned repo
     folder, or its GitHub `owner/repo`), then rerun with `--source "<answer>"`.
   - Exit 3, `Turned off here on purpose`: report it; flip it only if the user asks
     (`claude plugin enable 3d-print@3d-print --scope project`, run in the folder).
   - Exit 2, `no`: show the folder's `.claude/settings.json` and `claude plugin list` output.
   - `unknown`: the check could not start Claude; the install still ran. Say so.
4. **Tell the user** in Hebrew, right to left (unless they asked for another language), briefly: the folder is ready (and the version),
   and whether SolidCraft, the design tool, is installed (the `SolidCraft` line of `3dp env --check`, run in the
   plugin's toolkit; if missing, give https://solidcraft.io); plugins
   load when a session starts, so open a new Claude session in that folder (VS Code: a new Claude
   tab, or reopen the window), then say "start a print project", which creates `SPEC.md`,
   `PROJECT.md` and the project's folders.

## Rules

- Never install or enable the plugin at user scope, and never edit `~/.claude/settings.json`.
- The current session does not gain the plugin; only new sessions started in the folder do.
- Files written in the folder: `.claude/settings.json` only.
