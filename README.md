# 3d-print

A Claude Code plugin that takes you from a print idea to a finished print on the **FlashForge AD5X** (with its 4-colour filament feeder): it prepares the model, slices it, checks the printer, starts the print and watches it. No 3D printing experience needed.

<!-- demo.gif: render with `vhs docs/media/demo.tape` -->

## Quick start

You need a Mac on the same Wi-Fi as the printer, and [Claude Code](https://claude.com/claude-code) (it works in Claude Desktop and in the VS Code extension).

1. **Install** [uv](https://docs.astral.sh/uv/) (`brew install uv`) and [OrcaSlicer 2.5.1](https://github.com/OrcaSlicer/OrcaSlicer/releases).
2. **Install the plugin** (once). Clone this repo, then in Claude Code type:
   ```
   /plugin marketplace add /path/to/3d-print
   /plugin install 3d-print@3d-print
   ```
3. **Set up:** say `set up 3D printing`. Claude checks everything, prepares your projects folder and asks only for what it can't find (the printer's address and codes, your language). From then on the plugin works only in the projects folder (`~/Documents/3d-print-projects`); other folders don't see it. Details in [Getting started](docs/getting-started.md).
4. **Open Claude in the projects folder and say:** `start a print project`.

## What you can say

- "Set up 3D printing" / "is everything ready to print?"
- "Start a print project" / "continue my print project"
- "Slice this model and print it" (with an STL in your project folder)
- "What's the printer status?"
- "How is the print going? Show me the camera."
- "Pause the print" / "Cancel the print"

Claude replies in your language (Hebrew works too) and asks before anything physical happens.

## Docs

- [Getting started](docs/getting-started.md): connect the printer, first template, check it works
- [Printing](docs/printing.md): from project folder to a running print
- [Troubleshooting](docs/troubleshooting.md): symptom, then fix

## Licence

MIT, see [LICENSE](LICENSE). Models you download from other sites keep their own licences and authors; the plugin records them in each project's `SPEC.md`, and never ships them. "FlashForge" and "AD5X" are used only to say what the plugin works with.
