"""Run the user's own OrcaSlicer install from the command line (never bundled)."""

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from print3d.errors import EnvironmentProblem, Print3dError
from print3d.slicing.package import parse_header

MAC_ORCA = Path("/Applications/OrcaSlicer.app/Contents/MacOS/OrcaSlicer")
INSTALL_HINT = "Install OrcaSlicer 2.5.1 from https://orcaslicer.com (or set ORCA_SLICER to its executable path)"
LOG_TAIL_LINES = 20


@dataclass
class SliceResult:
    gcode: Path
    seconds: int
    used_g: list[float]
    total_g: float
    log: Path


def find_orca(env=os.environ) -> Path:
    override = env.get("ORCA_SLICER")
    if override:
        path = Path(override)
        if not path.is_file():
            raise EnvironmentProblem(
                f"ORCA_SLICER points to {override!r}, which is not an existing file", hint=INSTALL_HINT
            )
        return path
    if MAC_ORCA.exists():
        return MAC_ORCA
    found = shutil.which("orca-slicer")
    if found:
        return Path(found)
    raise EnvironmentProblem("OrcaSlicer was not found", hint=INSTALL_HINT)


def slice_project(project: Path, outdir: Path, timeout: int = 900, runner=subprocess.run) -> SliceResult:
    orca = find_orca()
    outdir.mkdir(parents=True, exist_ok=True)
    log = outdir / "slice.log"
    gcode = outdir / "plate_1.gcode"
    # Orca fails to write the project 3MF after slicing (non-zero exit); the target is
    # inside outdir so it never lands in the current directory.
    gcode.unlink(missing_ok=True)  # never mistake a previous run's output for this one
    log.unlink(missing_ok=True)
    cmd = [
        str(orca), "--slice", "0", "--outputdir", str(outdir),
        "--export-3mf", str(outdir / "unused.3mf"), str(project),
    ]
    try:
        proc = runner(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            encoding="utf-8", errors="replace", timeout=timeout,
        )
    except subprocess.TimeoutExpired as e:
        partial = e.output.decode(errors="replace") if isinstance(e.output, bytes) else (e.output or "")
        log.write_text(partial, encoding="utf-8")
        raise EnvironmentProblem(
            f"slicing took longer than {timeout} s", hint=f"Log: {log}"
        ) from e
    except OSError as e:
        raise EnvironmentProblem(
            f"could not run OrcaSlicer at {orca}: {e}", hint=INSTALL_HINT
        ) from e
    output = proc.stdout or ""
    log.write_text(output, encoding="utf-8")
    if not gcode.exists():
        tail = "\n".join(output.splitlines()[-LOG_TAIL_LINES:])
        raise Print3dError(
            f"OrcaSlicer produced no G-code (exit code {proc.returncode})",
            hint=f"Last log lines (full log: {log}):\n{tail}",
        )
    header = parse_header(gcode.read_text(encoding="utf-8", errors="replace"))
    return SliceResult(gcode, header.seconds, header.used_g, header.total_g, log)
