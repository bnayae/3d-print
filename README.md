# 3d-print

A Claude Code plugin that takes you from a print idea to a finished print on the **FlashForge AD5X** (with its 4-colour filament feeder): it designs parts with you live in [SolidCraft](https://solidcraft.io) (or prepares a downloaded model), slices it, checks the printer, starts the print and watches it. No 3D printing experience needed.

<!-- demo.gif: render with `vhs docs/media/demo.tape` -->

## Quick start

You need a Mac on the same Wi-Fi as the printer, and [Claude Code](https://claude.com/claude-code) in VS Code or a terminal. The plugin is installed per folder, never for your whole account; Claude Desktop doesn't load per-folder plugins reliably yet.

1. **Install** [uv](https://docs.astral.sh/uv/) (`brew install uv`), [OrcaSlicer 2.5.1](https://github.com/OrcaSlicer/OrcaSlicer/releases) (runs hidden, as the slicer) and, to design your own parts, [SolidCraft](https://solidcraft.io).
2. **Install the plugin into your projects folder.** Clone this repo, then in a terminal:

   ```bash
   claude plugin marketplace add /path/to/3d-print
   mkdir -p ~/Documents/3d-print-projects && cd ~/Documents/3d-print-projects
   claude plugin install 3d-print@3d-print --scope project
   ```

   Optional, for folders elsewhere: `cp -R /path/to/3d-print/user-skills/install-3d-print ~/.claude/skills/` gives every Claude session the `install-3d-print` skill; in any folder, say `install the 3d print plugin here`.
3. **Set up:** open Claude in `~/Documents/3d-print-projects` and say `set up 3D printing`. Claude checks everything and asks only for what it can't find (the printer's address and codes, your language). Every project it creates gets the plugin too. Details in [Getting started](docs/getting-started.md).
4. **In the projects folder, say:** `start a print project`.

## What you can say

- "Set up 3D printing" / "is everything ready to print?"
- "Start a print project" / "continue my print project"
- "Slice this model and print it" (with an STL in your project folder)
- "What's the printer status?"
- "How is the print going? Show me the camera."
- "Pause the print" / "Cancel the print"

Claude replies in Hebrew, right to left, unless you ask for another language (or set one in your profile during setup), and asks before anything physical happens.

## Docs

- [Getting started](docs/getting-started.md): connect the printer, first template, check it works
- [Printing](docs/printing.md): from project folder to a running print
- [Troubleshooting](docs/troubleshooting.md): symptom, then fix

## Licence

MIT, see [LICENSE](LICENSE). Models you download from other sites keep their own licences and authors; the plugin records them in each project's `SPEC.md`, and never ships them. "FlashForge" and "AD5X" are used only to say what the plugin works with.
