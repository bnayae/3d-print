"""Probe an AD5X on the LAN: read its state, or run a guarded filament load/unload.

    uv run --project toolkit python scripts/probe_ad5x.py read
    uv run --project toolkit python scripts/probe_ad5x.py load 1
    uv run --project toolkit python scripts/probe_ad5x.py unload 1

`read` never changes the printer. `load`/`unload` heat the nozzle and move filament,
so they ask y/N first. Secrets from printer.env are redacted from all output.
"""

from __future__ import annotations

import argparse
import json
import sys

from print3d.ad5x import station
from print3d.ad5x.http import HttpClient
from print3d.ad5x.tcp import TcpSession
from print3d.config import load_printer_config, redact
from print3d.errors import Print3dError


def _read(cfg) -> None:
    http = HttpClient(cfg)
    print("== TCP M115 / M105 / M119")
    for reply in TcpSession(cfg).run("~M115", "~M105", "~M119"):
        print(redact(reply, cfg))
    print("== HTTP /detail")
    print(redact(json.dumps(http.detail(), indent=2), cfg))
    print("== HTTP /gcodeList")
    for entry in http.gcode_list():
        print(f"{entry.get('gcodeFileName')}  tools={entry.get('gcodeToolCnt')}")


def _move(cfg, action: str, slot: int) -> None:
    verb = "load" if action == "load" else "unload"
    answer = input(f"This heats the nozzle and will {verb} slot {slot}. Continue? [y/N] ")
    if answer.strip().lower() != "y":
        print("Cancelled; nothing sent.")
        return
    fn = station.load_slot if action == "load" else station.unload_slot
    r = fn(HttpClient(cfg), slot)
    print(json.dumps({"ok": r.ok, "steps": r.steps, "seconds": round(r.seconds), "error": r.error}))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("read")
    for name in ("load", "unload"):
        sub.add_parser(name).add_argument("slot", type=int, choices=range(1, 5))
    args = p.parse_args(argv)
    cfg = load_printer_config()
    try:
        cfg.require_host()
        if args.cmd == "read":
            _read(cfg)
        else:
            _move(cfg, args.cmd, args.slot)
    except Print3dError as e:
        print(redact(f"{e}\n{e.hint or ''}", cfg), file=sys.stderr)
        return e.exit_code
    return 0


if __name__ == "__main__":
    sys.exit(main())
