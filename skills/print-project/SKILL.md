---
name: print-project
description: This skill should be used when the user has a new 3D print idea or wants to start or resume a print project, e.g. "start a print project", "new 3D print idea", "I have an idea for a print", "continue my print project", "where was I with the print", "what's next for my project", or in Hebrew "פרויקט הדפסה חדש", "יש לי רעיון להדפסה", "נמשיך את הפרויקט", "איפה עצרנו בהדפסה". It is the entry point and router of the 3d-print plugin. It reads or creates PROJECT.md, summarizes where things stand, and proposes the next stage.
---

# print-project: start or resume a print project

Entry point for every 3D print project on the FlashForge AD5X. Find the project, say where it stands in plain words, and propose one next stage. Do not do the stage's work here; hand off to the stage skill.

When the user already has a model or sliced file and asks to print, slice or send it ("print this", "תדפיס את זה"), use `prep-print` instead; this skill is for ideas and for starting or resuming a project.

## Ground rules

- **Language and people.** Read `~/.config/3d-print/user.md` if it exists: the preferred language, how to format it, and who in the household may use a project. Find out who is using this project (an adult or a child), record the role under **People** in `PROJECT.md` (names and other personal details go only in the project's `_private/` folder, which git ignores), and answer in that person's language. For Hebrew (or another right-to-left language), start every line, bullet and heading with a word in that language, or with an RLM mark (U+200F) when it must start with Latin text, a number or code, and avoid tables, so the chat aligns right. Keep file names, commands, tool names and error codes unchanged.
- The user is new to 3D printing. Use plain words, explain a term the first time it appears, one short sentence on why a step matters.
- Never ask what `PROJECT.md`, the project's files or the printer already answer. Pre-fill and show for confirmation instead.
- Mark the suggested answer "(recommended)" so the user can simply accept it.

## Running the toolkit

Run the `3dp` CLI as:

```bash
uv run --project "${CLAUDE_PLUGIN_ROOT}/toolkit" 3dp <command> ...
```

Always quote paths: project folders often contain spaces or Hebrew. Every command prints one JSON envelope `{ok, command, outputs, warnings, method, assumptions}` plus `error` and `hint` on failure (exit 2 = bad input, 3 = environment problem). Read `hint` and act on it; relay `warnings` in plain words.

## Step 1: find the project

Projects live under the **projects folder**: `PROJECTS_DIR` (env var or a line in `~/.config/3d-print/printer.env`), default `~/Documents/3d-print-projects`.

1. If the user names an existing folder, or the current directory contains `PROJECT.md`, use it.
2. Otherwise look for `PROJECT.md` in the projects folder (subfolders included, e.g. `greek-mythology/medusa-coin`) and offer the matches (most recently modified first, "(recommended)" on the top one).
3. If this is a new idea, propose a folder name from the idea (short, no special characters beyond spaces; group folders like `greek-mythology/` are fine), or use the one the user gave, and run with that **relative** name so it lands under the projects folder:

   ```bash
   uv run --project "${CLAUDE_PLUGIN_ROOT}/toolkit" 3dp init "<group/name>" --title "<title>"
   ```

   The JSON `outputs.dir` is the full path; use it from then on. An absolute path is used as-is.
   This creates `PROJECT.md`, `log.md`, `source/`, `preview/` and `print/`, and never overwrites existing files. Write the user's idea, in their words, into the **Brief** section, and who is using the project into **People**.

## Step 2: read the state

Read `PROJECT.md` (sections: People, Brief, Decisions, Source model, Parameters, Status, Next step) and skim the folder:

| Evidence | Stage it suggests |
| --- | --- |
| Brief still the placeholder text | brief |
| Brief filled, nothing in `source/` | find a model, or design one |
| STL/3MF in `source/`, no `print/build.json` | view / check, then prep-print |
| `print/build.json` and `<stem>.gcode.3mf` exist | prep-print (upload and start) |
| Status says printing | print-watch |
| Print finished, no entry in `log.md` | feedback |

When the stage looks like printing, a read-only `printer_status` call (ad5x MCP tool) can confirm it; read-only calls need no permission.

## Step 3: report and propose

Reply with:

1. One or two sentences: what the project is and where it stands.
2. What is already known (material, colours, size, model source and licence), so the user sees it was not forgotten.
3. **One** proposed next stage with a one-sentence reason, marked "(recommended)", plus at most two alternatives.

Example (Hebrew user):

> הפרויקט "מחזיק מפתחות" — יש מודל ב-source/ ועדיין לא חתכנו אותו להדפסה.
> הבא: הכנה להדפסה — אבדוק את הצבעים מול המדפסת ואכין קובץ. (מומלץ)

## Step 4: hand off and record

- When the user accepts, continue with the matching stage skill: `prep-print` for slicing, uploading and starting; `print-watch` for a running print or a printer error. For stages without a skill yet (brief, find a model, design, optimize, feedback), guide the user directly in the same spirit: ask only the questions that change the outcome.
- Material: PLA by default, but confirm it. If the brief points to another material (heat → PETG/ASA, flexible → TPU), say so and explain why; that material needs a template first (`3dp setup --from <file> --material <name>`), see `prep-print`.
- Third-party models: record licence, author and source URL in **Source model** and show them to the user.
- Update **Status** and **Next step** in `PROJECT.md` whenever a stage finishes or a decision is made; add decisions with their reason under **Decisions**. Keep entries short.
