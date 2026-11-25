# Getting started

Do these once. About 10 minutes.

## Checklist

- [ ] **uv** installed: `uv --version` prints a version (`brew install uv`).
- [ ] **OrcaSlicer 2.5.1** installed and opened once.
- [ ] **Printer on Wi-Fi**, same network as your computer. Note its IP: Settings → Network.
- [ ] **LAN Only mode on:** Settings → Network → LAN Only. This shows the **check code**.
- [ ] **Serial number:** Settings → About, or the label on the back.
- [ ] **`~/.config/3d-print/printer.env`** created (never share or commit this file):
  ```
  AD5X_HOST=192.168.1.50
  AD5X_SERIAL=your-serial-number
  AD5X_CHECK_CODE=your-check-code
  ```
- [ ] **macOS Local Network permission:** System Settings → Privacy & Security → Local Network → turn on **Claude** (and your terminal or editor if listed). Restart Claude afterwards.
- [ ] **Plugin loaded:** `claude --plugin-dir "/path/to/3d-print"`.
- [ ] **First template** (below).
- [ ] Close FlashPrint, OrcaSlicer's Device tab and the phone app: the printer talks to one app at a time.

## The first template

The plugin slices with your own OrcaSlicer, copying its printer settings from one file you made yourself.

1. In OrcaSlicer pick the printer **FlashForge AD5X 0.4 nozzle**, filament **PLA**, layer height **0.20 mm**.
2. Slice any small single-colour model, then **Export plate sliced file** (`.gcode.3mf`).
3. Run, with your own path:
   ```
   uv run --project "/path/to/3d-print/toolkit" 3dp setup --from "/path/to/test.gcode.3mf" --material PLA
   ```
   You should see `"ok": true`. Other materials (PETG, TPU) need their own template: repeat with `--material PETG`.

## Check it works

1. Type `/mcp`: `ad5x` should say **connected**.
2. Ask: **"What's the printer status?"** You should get the state (ready, printing...) and the four slots.

If either fails, see [Troubleshooting](troubleshooting.md). Ready? Say **"start a print project"**, or read [Printing](printing.md).
