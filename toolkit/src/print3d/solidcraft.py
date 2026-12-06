"""SolidCraft, the design tool: find it and launch its MCP server for the plugin.

`python -m print3d.solidcraft` replaces itself with `solidcraft-cli mcp`, allowed to write into
the projects folder. Its stdout is the MCP channel, so nothing is printed there; a missing
SolidCraft is reported on stderr, which Claude shows for a server that failed to start.
SolidCraft is an external program the user installs: nothing of it is shipped here.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

from print3d.config import projects_dir
from print3d.errors import EnvironmentProblem, Print3dError

MAC_CLI = Path("/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli")
BUNDLE_ID = "io.tangencylabs.solidcraft"
INSTALL_HINT = "Install SolidCraft from https://solidcraft.io (or set SOLIDCRAFT_CLI to its solidcraft-cli path)"
_CLI_IN_APP = Path("Contents/MacOS/solidcraft-cli")


def find_cli(env: Mapping[str, str] = os.environ, run=subprocess.run) -> Path:
    override = env.get("SOLIDCRAFT_CLI")
    if override:
        path = Path(override)
        if not path.is_file():
            raise EnvironmentProblem(
                f"SOLIDCRAFT_CLI points to {override!r}, which is not an existing file", hint=INSTALL_HINT)
        return path
    if MAC_CLI.is_file():
        return MAC_CLI
    try:
        found = run(["mdfind", f"kMDItemCFBundleIdentifier == '{BUNDLE_ID}'"],
                    capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        found = ""
    for line in found.splitlines():
        cli = Path(line.strip()) / _CLI_IN_APP
        if line.strip() and cli.is_file():
            return cli
    raise EnvironmentProblem("SolidCraft was not found", hint=INSTALL_HINT)


def mcp_argv(cli: Path, projects: Path, work: Path | None = None, home: Path | None = None) -> list[str]:
    """Every tool listed (the core set leaves out screenshot, save, set_parameter and documents).
    SolidCraft may write into the projects folder, and into the work folder Claude runs in when
    that lies outside it (the plugin can be on in any folder). Never the home folder or root."""
    argv = [str(cli), "mcp", "--all-tools", "--allow-path", str(projects)]
    if work is not None:
        work, home = work.resolve(), (home or Path.home()).resolve()
        if work not in (home, Path(work.anchor)) and not work.is_relative_to(projects.resolve()):
            argv += ["--allow-path", str(work)]
    return argv


# Hebrew names for common filament colours; the nearest one names a slot's material.
COLOUR_NAMES: tuple[tuple[str, tuple[int, int, int]], ...] = (
    ("לבן", (255, 255, 255)), ("שחור", (0, 0, 0)), ("אפור", (128, 128, 128)), ("כסוף", (192, 192, 192)),
    ("אדום", (200, 30, 40)), ("כתום", (240, 130, 20)), ("צהוב", (245, 215, 30)), ("ירוק", (20, 140, 70)),
    ("ירוק בהיר", (130, 210, 90)), ("תכלת", (80, 190, 230)), ("כחול", (30, 80, 200)), ("סגול", (130, 60, 170)),
    ("ורוד", (240, 120, 170)), ("חום", (120, 70, 35)), ("בז׳", (225, 200, 160)), ("זהב", (200, 160, 50)),
)
DENSITY = {"PLA": 1.24, "PETG": 1.27, "ABS": 1.04, "ASA": 1.07, "TPU": 1.21}
DEFAULT_DENSITY = 1.24
UNKNOWN_COLOUR = "#808080"  # a slot the printer reports with no colour
_HEX = re.compile(r"#?([0-9a-fA-F]{6})")


def _rgb(colour: str) -> tuple[int, int, int] | None:
    m = _HEX.fullmatch(colour)
    if not m:
        return None
    n = int(m.group(1), 16)
    return (n >> 16) & 255, (n >> 8) & 255, n & 255


def colour_name(colour: str) -> str:
    """The nearest named colour in Hebrew, or the text itself when it is no colour."""
    c = _rgb(colour)
    if c is None:
        return colour or "?"
    return min(COLOUR_NAMES, key=lambda e: 2 * (c[0] - e[1][0]) ** 2 + 4 * (c[1] - e[1][1]) ** 2
               + 3 * (c[2] - e[1][2]) ** 2)[0]


def _slot_prefix(slot: int) -> str:
    return f"חריץ {slot} ·"


def material_name(slot: int, material: str, colour: str) -> str:
    return f"{_slot_prefix(slot)} {material or '?'} · {colour_name(colour)}"


def plan_materials(slots: list[dict], existing: list[str]) -> list[dict]:
    """SolidCraft materials for the loaded slots: create one per slot, or edit the slot's existing one."""
    plan = []
    for s in slots:
        if not s.get("has_filament"):
            continue
        n, colour = int(s["slot"]), s.get("colour", "")
        rgb = _rgb(colour)
        item = {"op": "create", "slot": n, "name": material_name(n, s.get("material", ""), colour),
                "color": "#%02X%02X%02X" % rgb if rgb else UNKNOWN_COLOUR,
                "density_g_cm3": DENSITY.get((s.get("material") or "").upper(), DEFAULT_DENSITY)}
        old = next((e for e in existing if e.startswith(_slot_prefix(n) + " ") or e == _slot_prefix(n)), None)
        if old is not None:
            item = {**item, "op": "edit", "material": old}
        plan.append(item)
    return plan


def main() -> None:
    try:
        cli = find_cli()
    except Print3dError as e:
        print(f"{e}. {e.hint}", file=sys.stderr)
        sys.exit(1)
    os.execv(str(cli), mcp_argv(cli, projects_dir(), Path.cwd()))


if __name__ == "__main__":
    main()
