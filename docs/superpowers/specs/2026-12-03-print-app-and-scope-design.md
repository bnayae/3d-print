# Print app (phone, second screen, Claude desktop) and project-only install

Date: 2026-12-03. Status: design, awaiting approval.

## Intent

Two refinements, asked for together:

1. **Project-only install.** The 3d-print plugin (skills, the `ad5x` printer tools, the print pane) loads only when Claude works in `~/Documents/3d-print-projects` (and its project sub-folders). Other repos and folders must not see it: no skill descriptions, no printer tools, no pane.
2. **The print pane outside the editor.** The user wants to:
   - check a running print from the **Claude app on the phone**, kept in sync with the Mac;
   - put the pane on **another screen** and keep working in the Claude session without it taking half the session area;
   - have it work in **Claude desktop**.

## Goals

- One Claude app (a published artifact), "הדפסה", that shows the same state as the pane: project title and stage, whose turn it is and the todo text, printer state, progress, layer, time left, temperatures, IFS slots, and errors.
- Installed once as a desktop app from Claude desktop, it is the **bridge**: it polls the printer and the pane state on the Mac and saves a snapshot to the artifact's own `db`.
- The same artifact opened anywhere else (a browser, the Claude phone app, the artifact panel) shows the saved snapshot, live (`onSnapshot`), with its age ("עודכן לפני 20 שנ׳").
- The pane in VS Code and in Claude desktop's Code tab gets a **↗** button that opens the app.
- The plugin loads only in the projects folder and its sub-folders, in the terminal `claude`, the VS Code extension and Claude desktop's Code tab.

## Non-goals

- **No actions from the app.** הדפס (Print), choosing slots, fixing errors and replying stay in the Claude session. Proposed by Claude and accepted with option A: a page cannot type into a Claude Code chat, and every printer action goes through Claude's one-OK step (CLAUDE.md working rules).
- No camera picture in the app for now (a later addition: the bridge could upload a snapshot as an asset).
- No 3D model in the app; the existing **⤢ תלת-ממד** viewer link stays in the pane, and the app may link to `viewer_url` (https only).
- No separate cloud service, account or secret.

## Anti-goals (a failure even if it works)

- The app shows a stale state as if it were live. Every reading shows its age; past a threshold the app says the Mac app isn't updating.
- Printer secrets (`AD5X_SERIAL`, `AD5X_CHECK_CODE`), file paths under the home folder, or `_private/` content reach the `db`.
- The plugin still loads in an unrelated repo, or stops loading in a project folder.
- The phone is the only place something can be done: the user is never told to act from the app.

## Constraints

- An artifact in a browser or on the phone cannot reach the printer on the home network or run anything on the Mac. Only the installed desktop app (`desktop` capability, `"full-access"`) can run processes and read files.
- The desktop app's processes end when its window closes or the page reloads; with a menu-bar item, closing the window only hides it (macOS). So the bridge runs while the app runs.
- A GUI app's child processes may not have the user's shell `PATH`: find `uv` explicitly (login shell or a known path).
- The plugin's install path changes with each version (`~/.claude/plugins/cache/3d-print/3d-print/<version>`).
- Hebrew first: the app is `dir="rtl"`, right-aligned, item 1 on the right.
- `db` data is untrusted when read: set with `textContent`, links only `https://`.
- The repo is public: the artifact's slug and URL are per-user and live in local config, not in the repo.

## Approaches

| Approach | Trade-off | Decision |
| --- | --- | --- |
| **A. Installed Claude app on the Mac publishes state to its own `db`; every other copy reads it** | Phone and browser update only while the Mac app runs (menu-bar item keeps it alive) | **Chosen** (user, 2026-12-03) |
| B. Claude writes the snapshot (`db_write`) whenever a skill updates the pane | Nothing to install, but nobody updates during a long print, so the phone goes stale exactly when it matters | Rejected |
| C. The toolkit pushes to an outside cloud database, a web page reads it | New account and secrets, printer state outside Claude, more parts than a hobby project needs | Rejected |

Project-only install had one sensible way (below); stated to the user, not contested.

## Design

### Part 1: project-only install

- At user scope the plugin stays **installed** (so `scripts/update-local-install.sh` keeps updating one copy) but **disabled**: `"3d-print@3d-print": false` in `~/.claude/settings.json`.
- It is **enabled** in project settings: `.claude/settings.json` with `"enabledPlugins": {"3d-print@3d-print": true}` in the projects folder (written by `3dp env`) and in each project folder (written by `3dp init`, which already runs per project). Writing it at both levels covers whichever folder Claude is started in. Existing keys in those files are kept (merge, never overwrite).
- `update-local-install.sh` must leave the user-scope entry disabled after an update, and refresh the projects folder and each project (the steps in memory "plugin updates reach all projects" become part of the script, or a `3dp env --all` the script calls).
- **Verify** in a scratch folder and in a project folder, with the terminal `claude` and the VS Code extension's newer one: `claude plugin list` (enabled or not) and that skills and `ad5x` tools appear only in the project folder. Check Claude desktop's Code tab by opening a project folder and an unrelated one.
- **This repo and `../hello-3d-print` are "other folders"** (user, 2026-12-03): the plugin is off there. To test with the printer tools from the repo, start Claude with `claude --plugin-dir .`, which loads the working tree. `CLAUDE.md` and the "plugin updates reach all projects" memory change to say so; the check after an update counts the plugin loading in this repo as a failure.
- If project settings turn out not to enable a user-disabled plugin, fall back to installing at project scope in the projects folder and each project (`claude plugin install --scope project`), and say so in the plan.

### Part 2: the print app

**One page, two roles.** On load the page asks `claude.use("desktop")`:

- `desktop?.fs` present → **bridge mode** (the installed app on the Mac).
- otherwise → **viewer mode** (browser, phone, artifact panel). If `desktop?.install.state()` is `"available"`, show an "התקן כאפליקציה" button; if `"installed"`, an "פתח אפליקציה" button.

Both modes draw the same view from the same snapshot object.

**Bridge mode.**

- Finds the toolkit: reads `~/.claude/plugins/installed_plugins.json`, entry `3d-print@3d-print`, `installPath` + `/toolkit`.
- Every 3 s reads `pane.json` (path from `3dp pane where`, asked once) and the `build.json` it points to; polls `3dp status` every 10 s while printing, 60 s otherwise (the pane's own periods).
- Writes one `db` doc, `print/now`, only when it changed, one write at a time. It holds only display fields: `title`, `stage`, `todo {who,text}`, `viewer_url` (if https), `status` (the `PrinterStatus` fields minus `file` path details), `build` (`seconds`, `total_g`, `colours`, `mapping`), `bridge_at` (when the bridge last wrote), `status_at`. No paths, no secrets.
- Puts a menu-bar item ("menu-bar" permission) with the progress as its title while printing, so closing the window keeps the bridge running; sets its own Dock icon.
- No Mac notifications in this version (Claude's call): the pane already toasts in the editor, and two alerts per event would be noise. Can be added later with a "pane is alive" signal.
- Asks for `"full-access"` from a click ("התחל לעדכן") the first time, never bare on load. On later launches, when `permissions.state("full-access")` is already `"granted"`, it starts updating by itself (Claude's call). No login item: after a restart the user opens the app once; until then the phone shows the age and the "not updating" line.

**Viewer mode.**

- Subscribes once to `print/now`; a 10 s timer shows "אין נתונים עדיין" if nothing arrives.
- Shows the age of `bridge_at`; when it is older than about 2 minutes, a line says the Mac app isn't updating ("האפליקציה במק לא מעדכנת").
- Read-only. When `todo.who` is `user`, it shows the todo text and "ענה בצ׳אט של Claude".

**db rules.** Owner writes, owner reads: `db:{rules:[{path:"print",read:"owner",write:"owner"}]}` (the artifact stays private; nobody else is meant to see it).

**Where the source lives.** `app/print-app.html` in the repo (MIT, no personal data). Published with `publish_files`; the artifact's slug and URL saved locally in `~/.config/3d-print/app.json`. A `3dp app` command (or a step in `print-setup`) prints the URL and the install instruction.

**The pane's ↗ button.** Opens the installed app if `open -a` can find it, otherwise the artifact URL in the browser (`open <https url>`, which works on VS Code). The URL comes from `3dp pane where` (or a new `3dp app where`) reading `app.json`.

**Docs.** `docs/getting-started.md` gets two short steps: "the plugin works only in the projects folder" and "install the הדפסה app from Claude desktop, open it on your phone". `docs/printing.md` mentions the app and that it is view-only.

## Left to the builder

- Layout and styling of the app within the Hebrew-first rules; it may reuse the pane's sections and wording (`hooks/draw.tsx`, `hooks/logic.ts`).
- Whether the bridge reads `pane.json` directly or through a new `3dp` command that prints the whole snapshot as JSON (a single command is easier to test; the hooks module could use it too).
- The exact staleness threshold and polling periods.
- How the ↗ button finds the installed app (bundle name), and the fallback.
- Test approach: the toolkit parts with pytest as today; the page's pure logic (snapshot → view model, staleness) in a small module tested like `hooks/logic.ts`; a manual check on the phone.
