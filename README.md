# 3d-print

A Claude Code plugin that takes you from a print idea to a finished print on the **FlashForge AD5X** (4-slot IFS): it prepares the model, slices it, checks the printer, starts the print and watches it. No 3D printing experience needed.

<!-- demo.gif: render with `vhs docs/media/demo.tape` -->

## Quick start

You need [Claude Code](https://claude.com/claude-code) (Claude Desktop or the VS Code extension), a Mac or Linux computer on the same Wi-Fi as the printer, and the printer in **LAN Only** mode.

1. **Install the tools:** [uv](https://docs.astral.sh/uv/) (`brew install uv`) and [OrcaSlicer 2.5.1](https://github.com/OrcaSlicer/OrcaSlicer/releases).
2. **Add the plugin:** run `claude --plugin-dir "/path/to/3d-print"`, then type `/mcp` and check that `ad5x` is connected.
3. **Tell it about your printer:** create `~/.config/3d-print/printer.env`:
   ```
   AD5X_HOST=192.168.1.50
   AD5X_SERIAL=your-serial-number
   AD5X_CHECK_CODE=your-check-code
   ```
   Host: the printer's IP (Settings → Network). Serial: Settings → About, or the label on the back. Check code: turn on **LAN Only** in Settings → Network.
4. **Make one template** (once): in OrcaSlicer, slice any small single-colour PLA model with the *FlashForge AD5X 0.4 nozzle* profile, PLA, 0.20 mm, and export the sliced plate (`.gcode.3mf`). Then run:
   ```
   uv run --project "/path/to/3d-print/toolkit" 3dp setup --from "/path/to/test.gcode.3mf" --material PLA
   ```
5. **Say it:** open Claude Code in any folder and type `start a print project`.

Stuck? See [Getting started](docs/getting-started.md) and [Troubleshooting](docs/troubleshooting.md).

## What you can say

- "Start a print project" / "continue my print project"
- "Slice this model and print it" (with an STL in your project folder)
- "What's the printer status?"
- "How is the print going? Show me the camera."
- "Pause the print" / "Cancel the print"

Claude replies in your language (Hebrew works too) and asks before anything physical happens.

## Docs

- [Getting started](docs/getting-started.md): setup checklist and how to check it works
- [Printing](docs/printing.md): from project folder to a running print
- [Troubleshooting](docs/troubleshooting.md): symptom, then fix

## Licence

MIT, see [LICENSE](LICENSE). Models you download from other sites keep their own licences and authors; the plugin records them in each project's `PROJECT.md`, and never ships them. "FlashForge" and "AD5X" are used only to say what the plugin works with.
