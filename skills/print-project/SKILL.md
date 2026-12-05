---
name: print-project
description: This skill should be used when the user has a new 3D print idea or wants to start or resume a print project, e.g. "start a print project", "new 3D print idea", "I have an idea for a print", "continue my print project", "where was I with the print", "what's next for my project", or in Hebrew "פרויקט הדפסה חדש", "יש לי רעיון להדפסה", "נמשיך את הפרויקט", "איפה עצרנו בהדפסה". It is the entry point and router of the 3d-print plugin. It reads or creates PROJECT.md, summarizes where things stand, and proposes the next stage.
---

# print-project: start or resume a print project

Entry point for every 3D print project on the FlashForge AD5X. Find the project, say where it stands in plain words, and propose one next stage. Do not do the stage's work here; hand off to the stage skill.

When the user already has a model or sliced file and asks to print, slice or send it ("print this", "תדפיס את זה"), use `prep-print` instead; this skill is for ideas and for starting or resuming a project.

## Ground rules

- **Language and people.** Read `~/.config/3d-print/user.md` if it exists: the preferred language, how to format it, and who in the household may use a project. Find out who is using this project (an adult or a child), record the role under **People** in `PROJECT.md` (names and other personal details go only in the project's `_private/` folder, which git ignores), and use the language rule below.
- **Reply in Hebrew, right to left.** Every reply is in Hebrew unless the user asks for another language (then keep to it until they say otherwise, and record it in the profile's `## Language`); a profile that names another language sets that as the default instead. Hebrew must read fully right to left: start every line, bullet and heading with a real Hebrew word, and put Latin text, numbers, code, paths and URLs mid-sentence. Never write direction marks (RLM, U+200F) in any form: the chat shows them as raw text such as `\u200F`. No tables. Explanatory boxes (such as "Insight") are in Hebrew too. Keep file names, commands, tool names and error codes unchanged.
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

Projects live under the **projects folder**: `PROJECTS_DIR` (env var or a line in `~/.config/3d-print/printer.env`), default `~/Documents/3d-print-projects`. If that folder has no `CLAUDE.md` yet, or the user is new, run `print-setup` first.

1. If the user names an existing folder, or the current directory contains `SPEC.md` or `PROJECT.md`, use it.
2. Otherwise look for `PROJECT.md` in the projects folder (subfolders included, e.g. `greek-mythology/medusa-coin`) and offer the matches (most recently modified first, "(recommended)" on the top one).
3. If this is a new idea, propose a folder name from the idea (short, no special characters beyond spaces; group folders like `greek-mythology/` are fine), or use the one the user gave, and run with that **relative** name so it lands under the projects folder:

   ```bash
   uv run --project "${CLAUDE_PLUGIN_ROOT}/toolkit" 3dp init "<group/name>" --title "<title>"
   ```

   The JSON `outputs.dir` is the full path; use it from then on. An absolute path is used as-is.
   This creates `SPEC.md`, `PROJECT.md`, `log.md`, a project `CLAUDE.md`, and `source/`, `preview/`, `print/` and `_private/`, and never overwrites existing files. Continue with Step 1b.

## Step 1b: the spec (spec-driven)

`SPEC.md` is the source of truth for **what** we want and why, so the project can be resumed or reprinted from its files alone, without an old chat session.

1. Talk the idea through, asking only what changes the outcome (purpose, size, colours, material, strength or function, deadline). Pre-fill from what the user already said.
2. Write it into `SPEC.md`: **Goal** (their words), **People** (roles only), **Requirements**, **Constraints**, **Model** (source with licence, author and URL, or "design from scratch"), **Acceptance** (how we'll know it came out right), **Open questions**.
3. Show the user a short plain-words summary of the spec and confirm. Put a one-line summary in `PROJECT.md` **Brief**.
4. From then on, every decision (size, colour, material, layer height, a redesign) goes into **Decisions** in `SPEC.md` in the same turn, as `date: decision (reason)`.

For an older project without `SPEC.md`, run `3dp init` on it (it adds the file) and fill it from `PROJECT.md` and `log.md`.

## Step 2: read the state

Read `SPEC.md` first (what we want), then `PROJECT.md` (sections: People, Brief, Source model, Parameters, Status, Next step) and the end of `log.md`, and skim the folder:

| Evidence | Stage it suggests |
| --- | --- |
| `SPEC.md` Goal still the placeholder text | spec (Step 1b) |
| Spec filled, nothing in `source/` | find a model, or design one |
| STL/3MF in `source/`, no `print/build.json` | view / check, then prep-print |
| `print/build.json` and `<stem>.gcode.3mf` exist | prep-print (upload and start) |
| Status says printing | print-watch |
| Print finished, no entry in `log.md` | feedback |

When the stage looks like printing, a read-only `printer_status` call (ad5x MCP tool) can confirm it; read-only calls need no permission.

Then point the print pane at this project, with the stage you found (`idea`, `model`, `size`, `slice`, `ready`, `printing` or `feedback`):

```bash
uv run --project "${CLAUDE_PLUGIN_ROOT}/toolkit" 3dp pane set --project "<project>" --stage <stage>
```

The "הדפסה" pane beside the chat opens by itself and shows the stage, what the user needs to do, the model and the printer. `/print-pane` opens it by hand.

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
- Colours: when we design the model, give each colour its own part where the design allows (a lid, an insert, a badge that glues or snaps on), so each colour prints on its own plate with no colour changes. Keep colour that must sit inside one part to a few layers (top or bottom face, a band) rather than up the whole height. See `prep-print`'s `references/colour-plan.md`.
- Grips between parts (snap fit, clip, latch, any place two or more parts hold each other): the grip must be **firm and one-way**, so the parts don't come apart. Design it so, and check it in a downloaded model:
  - **One-way by default:** a hook whose catch face is square (90°) to the pull-out direction, so it locks and can't be pulled off; a ramp (about 30°) on the push-in side so it goes together by hand. Make it releasable (angled catch, release tab, screw, friction pin) only when the user asks. Record the choice in `SPEC.md` **Decisions**.
  - **Strong on both sides, filament only where the load is.** A grip fails at the hook, at the root where it grows from the part, or at the ledge it grabs; all three must be strong. Put the material there, not into the whole part:
    - The hook arm 1.6–2.5 mm thick: the walls (about 1.3 mm from each side) fill it completely, so it prints solid whatever the infill. A hook that catches by 1–1.5 mm (more than the gap between the parts, 0.2–0.3 mm per side). The arm at least about 5 times as long as it is thick, so it bends once without breaking (PLA is stiff).
    - The root: a local pad or rib about twice the arm's thickness where the arm meets the part, with a rounded root (0.5–1 mm fillet), where it would otherwise crack. Thicken that spot, not the whole part.
    - The ledge or surface the hook grabs: at least as thick as the arm and joined to a wall or rib, never a free thin lip.
  - **Print it strong:** lay the flexing arm along the layers (it bends within a layer, never across layer lines, where a printed hook snaps off).
  - A downloaded model whose grip is thinner or releasable: say so in one line and propose the fix (thicker arm, square catch) before printing.
- Third-party models: record licence, author and source URL in **Source model** and show them to the user.
- Update **Status** and **Next step** in `PROJECT.md` whenever a stage finishes; add every decision with its reason to **Decisions** in `SPEC.md`. Keep entries short.
