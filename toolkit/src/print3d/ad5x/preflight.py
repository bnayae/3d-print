"""Pre-print check: is the printer ready and does the IFS match the file's tools?

Pure function over data the caller already fetched; it does no I/O.
"""

from __future__ import annotations

from dataclasses import dataclass

from print3d.ad5x.mapping import ToolMapping
from print3d.ad5x.station import slots as parse_slots


@dataclass
class Check:
    name: str
    ok: bool
    detail: str
    fix: str | None


@dataclass
class PreflightReport:
    checks: list[Check]
    needed_slots: list[int]
    needs_feed_test: list[int]
    ok: bool

    def table(self) -> str:
        def cell(s: str | None) -> str:
            return (s or "").replace("|", "\\|").replace("\n", " ")

        rows = ["| Check | Result | Detail | Fix |", "| --- | --- | --- | --- |"]
        for c in self.checks:
            rows.append(
                f"| {cell(c.name)} | {'✅' if c.ok else '❌'} | {cell(c.detail)} | {cell(c.fix)} |"
            )
        return "\n".join(rows)


def _hex(colour: str) -> str:
    return (colour or "").strip().lstrip("#").lower()


def _hash(colour: str) -> str:
    bare = (colour or "").strip().lstrip("#").upper()
    return f"#{bare}" if bare else "(no colour)"


def _ready_check(detail: dict) -> Check:
    status = detail.get("status") or "unknown"
    error = detail.get("errorCode") or ""
    if status in ("completed", "cancel"):
        return Check(
            "Printer ready", False, f"status is '{status}'",
            "Clear the plate (remove the finished or cancelled print) so the printer returns to ready.",
        )
    if status != "ready":
        return Check(
            "Printer ready", False, f"status is '{status}'",
            "Wait for the current job to finish, or cancel it, until the printer is ready.",
        )
    if error:
        return Check(
            "Printer ready", False, f"error code {error}",
            "Clear the error on the printer's screen and check the filament path.",
        )
    return Check("Printer ready", True, "status ready, no error", None)


def _file_tool_ids(file_entry: dict, tool_count: int) -> set[int]:
    datas = file_entry.get("gcodeToolDatas") or []
    ids = {int(d["toolId"]) for d in datas if "toolId" in d}
    return ids or set(range(tool_count))


def _mapping_check(file_entry: dict, tool_count: int, mappings: list[ToolMapping]) -> Check:
    name = "Every tool mapped"
    expected = _file_tool_ids(file_entry, tool_count)
    given = [m.tool_id for m in mappings]
    problems: list[str] = []
    missing = sorted(expected - set(given))
    unknown = sorted(set(given) - expected)
    dupes = sorted({t for t in given if given.count(t) > 1})
    if missing:
        problems.append(f"missing tools {missing}")
    if unknown:
        problems.append(f"unknown tools {unknown}")
    if dupes:
        problems.append(f"duplicate tools {dupes}")
    bad_tools = sorted({m.tool_id for m in mappings if not 0 <= m.tool_id <= 3})
    if bad_tools:
        problems.append(f"tool ids out of range 0-3: {bad_tools}")
    bad_slots = sorted({m.slot_id for m in mappings if not 1 <= m.slot_id <= 4})
    if bad_slots:
        problems.append(f"slot ids out of range 1-4: {bad_slots}")
    if problems:
        return Check(
            name, False, "; ".join(problems),
            "Map every tool in the file to exactly one slot (tools 0-3, slots 1-4): "
            + "; ".join(problems) + ".",
        )
    return Check(name, True, f"{len(expected)} tool(s) mapped", None)


def preflight(detail: dict, file_entry: dict, mappings: list[ToolMapping]) -> PreflightReport:
    checks = [_ready_check(detail)]

    tool_count = int(file_entry.get("gcodeToolCnt") or 0)
    if tool_count < 1:
        checks.append(
            Check(
                "File has tool data", False, "the file reports 0 tools",
                "Re-package the file with `3dp package` so it carries tool and colour data.",
            )
        )
    else:
        checks.append(Check("File has tool data", True, f"{tool_count} tool(s)", None))

    checks.append(_mapping_check(file_entry, tool_count, mappings))

    by_slot = {s.slot: s for s in parse_slots(detail)}
    needed = sorted({m.slot_id for m in mappings})
    for m in sorted(mappings, key=lambda m: m.slot_id):
        name = f"Slot {m.slot_id} (tool {m.tool_id})"
        s = by_slot.get(m.slot_id)
        if s is None:
            checks.append(
                Check(name, False, "slot not reported by the printer",
                      "Check the filament station is connected and powered.")
            )
        elif not s.has_filament:
            checks.append(
                Check(name, False, "no filament detected",
                      f"Insert {m.material} filament into slot {m.slot_id}.")
            )
        elif _hex(s.colour) != _hex(m.tool_colour) or s.material.strip().lower() != m.material.strip().lower():
            # Compare what the FILE needs (tool_colour/material from gcodeToolDatas) with what the
            # slot reports. m.slot_colour is the slot's own colour, so it must never be the reference.
            have = f"{_hash(s.colour)} {s.material}"
            need = f"{_hash(m.tool_colour)} {m.material}"
            checks.append(
                Check(name, False, f"slot {m.slot_id} has {have}, tool {m.tool_id} needs {need}",
                      f"slot {m.slot_id} has {have} but tool {m.tool_id} needs {need} "
                      "\u2014 change the mapping or load that colour")
            )
        else:
            checks.append(Check(name, True, f"{s.material} {s.colour}", None))

    # hasFilament only sees filament at the IFS inlet, not that it reaches the toolhead
    # ("material run out" / E0103 happened with hasFilament true), so always feed-test.
    return PreflightReport(
        checks=checks,
        needed_slots=needed,
        needs_feed_test=list(needed),
        ok=all(c.ok for c in checks),
    )
