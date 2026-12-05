"""SolidCraft, the design tool: find it and launch its MCP server for the plugin.

`python -m print3d.solidcraft` replaces itself with `solidcraft-cli mcp`, allowed to write into
the projects folder. Its stdout is the MCP channel, so nothing is printed there; a missing
SolidCraft is reported on stderr, which Claude shows for a server that failed to start.
SolidCraft is an external program the user installs: nothing of it is shipped here.
"""

from __future__ import annotations

import os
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


def mcp_argv(cli: Path, projects: Path) -> list[str]:
    return [str(cli), "mcp", "--allow-path", str(projects)]


def main() -> None:
    try:
        cli = find_cli()
    except Print3dError as e:
        print(f"{e}. {e.hint}", file=sys.stderr)
        sys.exit(1)
    os.execv(str(cli), mcp_argv(cli, projects_dir()))


if __name__ == "__main__":
    main()
