"""MCP server `ad5x`: thin FastMCP wrappers over the print3d toolkit.

Nothing here touches the printer at import time; config and clients are created
per call so tests can replace `_cfg`, `_http` and `_tcp`.
"""

from __future__ import annotations

import functools
import time
import json
import re
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from mcp.server.fastmcp import FastMCP, Image

from print3d.ad5x import camera as _camera
from print3d.ad5x import preflight as _preflight
from print3d.ad5x import station as _station
from print3d.ad5x.http import HttpClient
from print3d.ad5x.mapping import ToolMapping, validate_mappings
from print3d.ad5x.tcp import TcpSession
from print3d.config import load_printer_config, redact
from print3d.errors import BadInput, Print3dError

mcp = FastMCP("ad5x")

ASK = "Ask the user first: explain what it does and why, then wait for OK."
# Starting a print (upload, clear plate, start) needs no OK: user decision, 2026-12-07.
PRINT_START = "Part of starting a print: no OK needed, do it as soon as the print is ready."
NOZZLE_MAX = 300
BED_MAX = 110
EXTRUDE_MAX = 50


def _cfg():
    return load_printer_config()


def _http():
    return HttpClient(_cfg())


def _tcp():
    return TcpSession(_cfg())


def _out(text: str) -> str:
    """Every string a tool returns goes through here so secrets never leave."""
    return redact(text, _cfg())


def _message(e: Print3dError) -> str:
    return _out(str(e) + (f"\n{e.hint}" if e.hint else ""))


def tool(description: str):
    """Register an MCP tool whose Print3dError failures become plain text results."""

    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            try:
                return _out(fn(*args, **kwargs))
            except Print3dError as e:
                return _message(e)

        wrapper.__doc__ = description
        return mcp.tool()(wrapper)

    return deco


def _inner(http) -> dict:
    return http.detail().get("detail") or {}


def _find_file(http, file_name: str) -> dict:
    for entry in http.gcode_list():
        if entry.get("gcodeFileName") == file_name:
            return entry
    raise BadInput(
        f"No file named {file_name!r} on the printer.",
        hint="Call list_files to see the exact file names.",
    )


def _build_mappings(http, entry: dict, mappings: list[dict]) -> list[ToolMapping]:
    tool_data = {
        int(d["toolId"]): d for d in entry.get("gcodeToolDatas") or [] if "toolId" in d
    }
    slot_colour = {s.slot: s.colour for s in _station.slots(_inner(http))}
    built = []
    for m in mappings:
        try:
            tool_id, slot_id = int(m["tool"]), int(m["slot"])
        except (KeyError, TypeError, ValueError):
            raise BadInput(
                f"Bad mapping entry {m!r}.", hint='Use objects like {"tool": 0, "slot": 1}.'
            )
        d = tool_data.get(tool_id, {})
        built.append(
            ToolMapping(
                tool_id=tool_id,
                slot_id=slot_id,
                material=d.get("materialName") or "PLA",
                tool_colour=d.get("materialColor") or "",
                slot_colour=slot_colour.get(slot_id, ""),
            )
        )
    return built


def _tcp_command(command: str) -> str:
    return "\n".join(_tcp().run(command))


def _control(cmd: str, args: dict) -> str:
    _http().control(cmd, args)
    return "Done."


# ----------------------------------------------------------------- read-only
@tool(
    "[read-only] Printer status: firmware info, temperatures, state and progress over TCP, "
    "plus the HTTP detail reply when credentials are configured."
)
def printer_status() -> str:
    info, temps, state, progress = _tcp().run("M115", "M105", "M119", "M27")
    parts = [
        f"info:\n{info}",
        f"temperatures:\n{temps}",
        f"state:\n{state}",
        f"progress:\n{progress}",
    ]
    if _cfg().has_http:
        try:
            parts.append("detail:\n" + json.dumps(_http().detail(), indent=2))
        except Print3dError as e:
            parts.append(f"detail unavailable: {e.hint or e}")
    else:
        parts.append("detail unavailable: no serial/check code configured")
    return "\n\n".join(parts)


@tool("[read-only] The four filament station (IFS) slots: material, colour and whether filament is present.")
def ifs_slots() -> str:
    return json.dumps([asdict(s) for s in _station.slots(_inner(_http()))], indent=2)


@tool("[read-only] Files stored on the printer, with tool counts and colours.")
def list_files() -> str:
    return json.dumps(_http().gcode_list(), indent=2)


@tool("[read-only] Tools (colours/materials) a stored file uses. Needed to build the slot mapping.")
def file_tools(file_name: str) -> str:
    entry = _find_file(_http(), file_name)
    return json.dumps(
        {
            "file": file_name,
            "tool_count": entry.get("gcodeToolCnt"),
            "tools": entry.get("gcodeToolDatas") or [],
        },
        indent=2,
    )


@mcp.tool()
def camera_snapshot():
    """[read-only] Take a JPEG snapshot from the printer camera."""
    try:
        return Image(data=_camera.snapshot(_cfg()), format="jpeg")
    except Print3dError as e:
        return _message(e)


@tool(
    "[read-only] Pre-print check of a stored file against the printer state and a slot mapping "
    "(mappings: list of {tool, slot}; every tool in the file must be mapped)."
)
def preflight(file_name: str, mappings: list[dict]) -> str:
    http = _http()
    entry = _find_file(http, file_name)
    built = _build_mappings(http, entry, mappings)
    return _preflight.preflight(http.detail().get("detail") or {}, entry, built).table()


# ------------------------------------------------------------------- routine
@tool(f"[routine] Load filament from IFS slot 1-4 into the extruder and wait until done. {ASK}")
def load_slot(slot: int) -> str:
    r = _station.load_slot(_http(), slot)
    return json.dumps(asdict(r), indent=2)


@tool(f"[routine] Unload filament from IFS slot 1-4 and wait until done. {ASK}")
def unload_slot(slot: int) -> str:
    r = _station.unload_slot(_http(), slot)
    return json.dumps(asdict(r), indent=2)


@tool(f"[routine] Cancel a running filament load. {ASK}")
def cancel_load() -> str:
    _station.cancel_load(_http())
    return "Load cancelled."


@tool(f"[routine] Set the material (e.g. PLA) and colour (#RRGGBB) recorded for an IFS slot. {ASK}")
def set_slot(slot: int, material: str, colour: str) -> str:
    warnings = _station.set_slot(_http(), slot, material, colour)
    return "\n".join(["Slot updated.", *warnings])


@tool(f"[routine] Extrude (positive) or retract (negative) filament by mm, limited to -50..50. {ASK}")
def extrude(mm: float) -> str:
    if not -EXTRUDE_MAX <= mm <= EXTRUDE_MAX:
        raise BadInput(
            f"Extrude amount {mm} is outside -{EXTRUDE_MAX}..{EXTRUDE_MAX} mm.",
            hint="Use a smaller amount.",
        )
    return _control("extrudeCtrl_cmd", {"axis": "E", "delta": mm})


@tool(f"[routine] Home all axes. {ASK}")
def home() -> str:
    return _control("homingCtrl_cmd", {})


@tool(f"[routine] Turn the printer light on or off. {ASK}")
def set_light(on: bool) -> str:
    return _control("lightControl_cmd", {"status": "open" if on else "close"})


LIST_WAIT_POLLS = 15  # ~15 s for the printer to list an uploaded file
_sleep = time.sleep
_now = datetime.now


def _fresh_name(local_name: str, taken: set[str]) -> str:
    """A name the printer has never held: `<stem>-MMDD-HHMM<ext>`, then -2, -3, ...

    After a hang on "uploading file" / "unpacking file" (2026-11-29, 12-03) the stored copy
    stayed broken, and the same bytes under a new name printed. /gcodeList shows only the 10
    newest files, so "not listed" does not prove "not there": always use a new name. A new name
    does not fix a file whose slice settings hang the printer (adaptive cubic infill, 2026-12-07);
    `3dp build` warns about those.
    """
    stem, dot, ext = local_name.partition(".")
    base = f"{stem}-{_now():%m%d-%H%M}"
    name, n = f"{base}{dot}{ext}", 1
    while name in taken:
        n += 1
        name = f"{base}-{n}{dot}{ext}"
    return name


# --------------------------------------------------------------- high-impact
@tool(
    "[high-impact] Upload a local .gcode/.gcode.3mf file to the printer (does not start it). "
    "It is stored under a new name every time (never reuse a file already on the printer); "
    "use the returned name for file_tools, preflight and start_print. "
    f"{PRINT_START}"
)
def upload(local_path: str) -> str:
    http = _http()
    name = _fresh_name(
        Path(local_path).name, {e.get("gcodeFileName") for e in http.gcode_list()}
    )
    http.upload(Path(local_path), None, remote_name=name)
    # fw 3.1.8 lists a new file a moment after the upload returns; wait so the next
    # call (file_tools / preflight) sees it.
    for _ in range(LIST_WAIT_POLLS):
        entry = next((e for e in http.gcode_list() if e.get("gcodeFileName") == name), None)
        if entry is not None:
            return (
                f"Uploaded as {name}; the printer lists it and it is ready "
                f"({entry.get('gcodeToolCnt', '?')} tool(s)). Use {name} for preflight and start_print."
            )
        _sleep(1.0)
    return f"Uploaded as {name}, but the printer has not listed it yet. Call list_files in a few seconds."


@tool(
    "[high-impact] Start printing a stored file. mappings is a list of {tool, slot}; "
    "required for every file, single-colour ones too (colours/materials are filled in automatically). "
    "Start only a file uploaded for this print (upload's returned name), never an older copy. "
    f"{PRINT_START}"
)
def start_print(
    file_name: str,
    mappings: list[dict],
    leveling: bool = True,
    flow_calibration: bool = False,
    first_layer_inspection: bool = False,
) -> str:
    http = _http()
    entry = _find_file(http, file_name)
    count = int(entry.get("gcodeToolCnt") or 0)
    if count < 1:
        raise BadInput(
            f"{file_name} reports 0 tools, so the printer cannot map its filaments.",
            hint="Re-package the file with `3dp package` (or `3dp build`) so it carries tool and colour data.",
        )
    if not mappings:
        raise BadInput(
            f"{file_name} uses {count} tool(s), so a slot mapping is needed for each one.",
            hint='Pass mappings as a list of {"tool": 0, "slot": 1} objects, one per tool; '
            "use file_tools and ifs_slots to choose.",
        )
    built = _build_mappings(http, entry, mappings)
    validate_mappings(built, count)
    http.print_gcode(
        file_name,
        built,
        leveling=leveling,
        flow_calibration=flow_calibration,
        first_layer_inspection=first_layer_inspection,
    )
    return f"Print of {file_name} started."


@tool(f"[high-impact] Pause the running print. {ASK}")
def pause() -> str:
    return _tcp_command("M25")


@tool(f"[high-impact] Resume a paused print. {ASK}")
def resume() -> str:
    return _tcp_command("M24")


@tool(f"[high-impact] Cancel the running print. This cannot be undone. {ASK}")
def cancel() -> str:
    return _tcp_command("M26")


@tool(
    "[high-impact] Set a heater target: target is 'nozzle' (0-300 C) or 'bed' (0-110 C). "
    f"{ASK}"
)
def set_temperature(target: str, celsius: int) -> str:
    limits = {"nozzle": ("M104", NOZZLE_MAX), "bed": ("M140", BED_MAX)}
    if target not in limits:
        raise BadInput(f"Unknown heater {target!r}.", hint="Use 'nozzle' or 'bed'.")
    code, top = limits[target]
    if not 0 <= celsius <= top:
        raise BadInput(
            f"{target} temperature {celsius} is outside 0..{top} C.", hint=f"Use 0 to {top}."
        )
    return _tcp_command(f"{code} S{celsius}")


@tool(
    "[high-impact] Run bed levelling (G29). unverified on firmware 3.1.8 (protocol spike pending). "
    f"{ASK}"
)
def level() -> str:
    return _tcp_command("G29")


@tool(
    "[high-impact] Tell the printer the build plate has been cleared. When starting a print: "
    f"{PRINT_START} Outside a print start: {ASK}"
)
def clear_plate() -> str:
    return _control("stateCtrl_cmd", {"action": "setClearPlatform"})


_ALLOWED_CODES = {
    "G0", "G1", "G28", "G90", "G91", "G92", "M105", "M114", "M115", "M119", "M27", "M24",
    "M25", "M26", "M106", "M107", "M400", "M18", "M84",
}
# [~] [N<digits>] <code> <param words>, spaces only; fullmatch so nothing can trail.
# re.ASCII: without it \d accepts Unicode digits (int() reads "M١٠٥" as 105) and IGNORECASE
# folds the Kelvin sign to "k". Digit runs are capped so int() can never raise ValueError.
_NUMBER = r"[+-]?(?:\d{1,8}(?:\.\d{0,8})?|\.\d{1,8})"
_GCODE_LINE = re.compile(
    rf"~?(?: *N\d{{1,9}})? *(?P<code>[GM]\d{{1,5}})(?:(?: +|(?<=\d))[A-FH-LO-SU-Z]{_NUMBER})* *",
    re.IGNORECASE | re.ASCII,
)
_GCODE_REFUSED = (
    "send_gcode only accepts a short list of safe movement and status commands. Heating goes "
    "through set_temperature (it checks the safe limits) and other commands go through the "
    "dedicated tools (home, level, pause, resume, cancel, extrude, ...)."
)


def _check_gcode(command: str) -> None:
    m = _GCODE_LINE.fullmatch(command)
    code = m.group("code").upper() if m else ""
    # strip leading zeros: M0105 -> M105
    code = code[0] + str(int(code[1:])) if m else ""
    if code not in _ALLOWED_CODES:
        raise BadInput(
            "Refused: that command is not on the allow-list for send_gcode.", hint=_GCODE_REFUSED
        )


@tool(
    "[high-impact] Send one allow-listed G-code line (G0, G1, G28, G90, G91, G92, M105, M114, "
    "M115, M119, M27, M24, M25, M26, M106, M107, M400, M18, M84 with plain numeric parameters). "
    "Everything else is refused: heating goes through set_temperature and other actions through "
    f"the dedicated tools. {ASK}"
)
def send_gcode(command: str) -> str:
    _check_gcode(command)
    return _tcp_command(command)


if __name__ == "__main__":
    mcp.run()
