"""Printer state as one plain dict, for the print pane (read-only).

`parse_status` is a pure function over the inner `/detail` object; `read_status` fetches it and
never raises for an unreachable printer (being off is normal). A field the printer doesn't
report is left out rather than guessed. Only `status`, `errorCode`, `rightTemp`/`rightTargetTemp`,
`platTemp`, `printProgress`, `printLayer` and `matlStationInfo` are verified on fw 3.1.8; the
rest follow community docs until a live reply is recorded.
"""

from __future__ import annotations

import json
from datetime import datetime

from print3d.ad5x.http import HttpClient
from print3d.ad5x.station import slots as parse_slots
from print3d.config import PrinterConfig, redact
from print3d.errors import Print3dError

STATES = {
    "ready": "ready", "printing": "printing", "pause": "paused", "pausing": "paused",
    "paused": "paused", "completed": "completed", "cancel": "cancelled", "canceled": "cancelled",
    "cancelled": "cancelled", "error": "error", "busy": "busy",
}


def _num(d: dict, key: str):
    v = d.get(key)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def parse_status(detail: dict, checked_at: str) -> dict:
    out: dict = {"reachable": True, "state": STATES.get(str(detail.get("status", "")).lower(), "unknown"),
                 "checked_at": checked_at}
    progress = _num(detail, "printProgress")
    if progress is not None:
        out["progress"] = round(progress / 100 if progress > 1 else progress, 4)
    for key, name in (("printLayer", "layer"), ("targetPrintLayer", "layers"),
                      ("printDuration", "elapsed_s"), ("estimatedTime", "remaining_s")):
        v = _num(detail, key)
        if v is not None:
            out[name] = v
    p, elapsed = out.get("progress"), out.get("elapsed_s")
    if "remaining_s" not in out and p and p > 0.02 and elapsed is not None:
        out["remaining_s"] = round(elapsed * (1 - p) / p)
    for keys, name in ((("rightTemp", "rightTargetTemp"), "nozzle"), (("platTemp", "platTargetTemp"), "bed")):
        now, target = _num(detail, keys[0]), _num(detail, keys[1])
        if now is not None:
            out[name] = [now, target]
    code = str(detail.get("errorCode") or "").strip()
    out["error"] = code if code and code != "0" else None
    if detail.get("printFileName"):
        out["file"] = detail["printFileName"]
    out["slots"] = [{"slot": s.slot, "colour": s.colour, "material": s.material, "has_filament": s.has_filament}
                    for s in parse_slots(detail)]
    # F4: during warm-up currentSlot still names the previous slot; trust it from layer 1 on.
    current = (detail.get("matlStationInfo") or {}).get("currentSlot")
    out["active_slot"] = current if current and (out.get("layer") or 0) >= 1 else None
    return out


def unreachable(checked_at: str, reason: str) -> dict:
    return {"reachable": False, "state": "unknown", "checked_at": checked_at, "reason": reason}


def read_status(cfg: PrinterConfig, http: HttpClient | None = None) -> dict:
    at = datetime.now().isoformat(timespec="seconds")
    if not cfg.has_http:
        return unreachable(at, "no serial/check code configured")
    try:
        detail = (http or HttpClient(cfg, timeout=3.0)).detail().get("detail") or {}
        result = parse_status(detail, at)
    except Print3dError as e:
        result = unreachable(at, e.hint or str(e))
    return json.loads(redact(json.dumps(result, ensure_ascii=False), cfg))
