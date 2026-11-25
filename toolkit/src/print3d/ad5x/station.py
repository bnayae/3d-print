"""AD5X IFS filament station: load, unload, cancel and slot configuration.

Action codes and state fields come from community docs for firmware 1.2.1 and are
still to be verified on 3.1.8, so they live in module constants.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Callable

from print3d.errors import BadInput, PrinterUnreachable

ACTION_LOAD = 0
ACTION_UNLOAD = 1
ACTION_CANCEL = 2
STEP_COMPLETE = 6
SLOT_COUNT = 4
MAX_POLL_FAILURES = 3  # consecutive unreachable polls tolerated
STALE_GRACE = 5.0  # seconds before a step 6 with no earlier movement is trusted
LOAD_TIMEOUT = 300.0  # fw 3.1.8 load of slot 1 took 139 s (steps 1,2,3,6); keep a wide margin

# Only the four colours known so far; replaced by the full 24 once the spike records them.
KNOWN_COLOURS: tuple[str, ...] = ("#161616", "#067749", "#F98D33", "#FFFFFF")
MATERIALS = ("PLA", "PLA-CF", "ABS", "PETG", "PETG-CF", "TPU", "SILK")

_RGB = re.compile(r"^#[0-9A-Fa-f]{6}$")


@dataclass
class SlotInfo:
    slot: int
    has_filament: bool
    material: str
    colour: str


@dataclass
class LoadResult:
    slot: int
    ok: bool
    steps: list[int]
    seconds: float
    error: str | None


def slots(detail: dict) -> list[SlotInfo]:
    """Parse the inner `detail` object (the value of the reply's "detail" key)."""
    infos = (detail.get("matlStationInfo") or {}).get("slotInfos") or []
    return [
        SlotInfo(
            slot=int(i.get("slotId", 0)),
            has_filament=bool(i.get("hasFilament")),
            material=i.get("materialName") or "",
            colour=i.get("materialColor") or "",
        )
        for i in infos
    ]


def _check_slot(slot: int) -> None:
    if not isinstance(slot, int) or not 1 <= slot <= SLOT_COUNT:
        raise BadInput(
            f"Slot must be 1 to {SLOT_COUNT}, got {slot!r}.",
            hint=f"The filament station has slots 1 to {SLOT_COUNT}.",
        )


def _inner(http) -> dict:
    return http.detail().get("detail") or {}


def _run(http, action: int, slot: int, wait: bool, timeout: float, poll: float, sleep, clock) -> LoadResult:
    _check_slot(slot)
    start = clock()
    http.control("ms_cmd", {"action": action, "slot": slot})
    steps: list[int] = []
    if not wait:
        return LoadResult(slot, True, steps, 0.0, None)
    moved = False  # saw a step other than 6 since the command, so a 6 is not left over
    failures = 0
    while True:
        elapsed = clock() - start
        try:
            d = _inner(http)
            failures = 0
        except PrinterUnreachable as e:
            failures += 1
            if failures >= MAX_POLL_FAILURES:
                return LoadResult(
                    slot, False, steps, elapsed,
                    f"printer unreachable during operation: {e.hint or e}",
                )
            sleep(poll)
            continue
        info = d.get("matlStationInfo") or {}
        step = int(info.get("stateStep") or 0)
        elapsed = clock() - start
        if step != STEP_COMPLETE:
            moved = True
        # A 6 may be left over from the previous operation. Trust it once we have seen
        # movement, or after a grace window if the action field matches (fast finish).
        done = step == STEP_COMPLETE and (
            moved or (elapsed >= STALE_GRACE and info.get("stateAction") == action + 1)
        )
        if step and (step != STEP_COMPLETE or done) and (not steps or steps[-1] != step):
            steps.append(step)
        if d.get("errorCode"):
            return LoadResult(slot, False, steps, elapsed, f"printer error {d['errorCode']}")
        if done:
            return LoadResult(slot, True, steps, elapsed, None)
        if elapsed >= timeout:
            return LoadResult(slot, False, steps, elapsed, "timeout")
        sleep(poll)


def load_slot(
    http, slot: int, wait: bool = True, timeout: float = LOAD_TIMEOUT, poll: float = 1.0,
    sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic,
) -> LoadResult:
    return _run(http, ACTION_LOAD, slot, wait, timeout, poll, sleep, clock)


def unload_slot(
    http, slot: int, wait: bool = True, timeout: float = LOAD_TIMEOUT, poll: float = 1.0,
    sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic,
) -> LoadResult:
    return _run(http, ACTION_UNLOAD, slot, wait, timeout, poll, sleep, clock)


def cancel_load(http) -> None:
    """Cancel the running load. The slot arg is currentLoadSlot, or 0 when nothing is loading."""
    current = (_inner(http).get("matlStationInfo") or {}).get("currentLoadSlot") or 0
    http.control("ms_cmd", {"action": ACTION_CANCEL, "slot": int(current)})


def set_slot(http, slot: int, material: str, colour: str) -> list[str]:
    """Set a slot's material and colour. Returns warnings (the firmware validates nothing)."""
    _check_slot(slot)
    material = material.upper()
    if material not in MATERIALS:
        raise BadInput(
            f"Unknown material {material!r}.", hint=f"Use one of: {', '.join(MATERIALS)}."
        )
    if not _RGB.match(colour):
        raise BadInput(f"Colour {colour!r} is not #RRGGBB.", hint="Example: #F98D33.")
    colour = colour.upper()
    warnings = []
    if colour not in KNOWN_COLOURS:
        warnings.append(f"Colour {colour} is not one of the printer's known colours; sending anyway.")
    http.control("msConfig_cmd", {"slot": slot, "mt": material, "rgb": colour})
    return warnings
