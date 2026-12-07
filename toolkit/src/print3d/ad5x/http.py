"""AD5X HTTP API client (port 8898). Every request carries serialNumber + checkCode."""

from __future__ import annotations

from pathlib import Path

import httpx

from print3d.ad5x.mapping import ToolMapping, mappings_header, mappings_json, validate_mappings
from print3d.config import PrinterConfig, redact
from print3d.errors import BadInput, PrinterApiError, PrinterUnreachable

HTTP_PORT = 8898
UPLOAD_TIMEOUT = 300


def _flag(value: bool) -> str:
    return "true" if value else "false"


class HttpClient:
    def __init__(
        self,
        cfg: PrinterConfig,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 8.0,
    ):
        self.cfg = cfg
        self.timeout = timeout
        self._transport = transport

    # ------------------------------------------------------------ endpoints
    def detail(self) -> dict:
        return self._post("/detail")

    def gcode_list(self) -> list[dict]:
        return self._post("/gcodeList").get("gcodeListDetail") or []

    def control(self, cmd: str, args: dict) -> dict:
        return self._post("/control", payload={"cmd": cmd, "args": args})

    def print_gcode(
        self,
        file_name: str,
        mappings: list[ToolMapping] | None,
        leveling: bool = True,
        flow_calibration: bool = False,
        first_layer_inspection: bool = False,
    ) -> dict:
        body: dict = {
            "fileName": file_name,
            "levelingBeforePrint": leveling,
            "flowCalibration": flow_calibration,
            "firstLayerInspection": first_layer_inspection,
            "useMatlStation": False,
        }
        if mappings:
            validate_mappings(mappings, len(mappings))
            # Any IFS mapping, one colour included, needs useMatlStation=true. Observed on fw 3.1.8
            # (2026-11-26): false with one mapping made the printer feed nothing (currentLoadSlot 0).
            body["materialMappings"] = mappings_json(mappings)
            body["useMatlStation"] = True
            body["gcodeToolCnt"] = len(mappings)
        return self._post("/printGcode", **body)

    def upload(
        self,
        path: Path,
        mappings: list[ToolMapping] | None,
        print_now: bool = False,
        leveling: bool = True,
        remote_name: str | None = None,
    ) -> dict:
        """Send a file; `remote_name` is the name the printer stores it under (default: its own)."""
        self._need_creds()
        path = Path(path)
        if not path.is_file():
            raise BadInput(f"File not found: {path}", hint="Check the path to the file to upload.")
        headers = {
            "serialNumber": self.cfg.serial,
            "checkCode": self.cfg.check_code,
            "fileSize": str(path.stat().st_size),
            "printNow": _flag(print_now),
            "levelingBeforePrint": _flag(leveling),
            "useMatlStation": "false",
        }
        if mappings:
            validate_mappings(mappings, len(mappings))
            headers["useMatlStation"] = "true"  # one colour too, see print_gcode
            headers["gcodeToolCnt"] = str(len(mappings))
            headers["materialMappings"] = mappings_header(mappings)
        with path.open("rb") as f:
            return self._request(
                "/uploadGcode",
                timeout=UPLOAD_TIMEOUT,
                headers=headers,
                files={"gcodeFile": (remote_name or path.name, f, "application/octet-stream")},
            )

    # ------------------------------------------------------------- plumbing
    def _need_creds(self) -> None:
        self.cfg.require_host()
        if not self.cfg.has_http:
            raise BadInput(
                "Printer serial number and check code are not configured.",
                hint="Add AD5X_SERIAL and AD5X_CHECK_CODE to printer.env (see the setup guide).",
            )

    def _post(self, path: str, **body) -> dict:
        self._need_creds()
        payload = {"serialNumber": self.cfg.serial, "checkCode": self.cfg.check_code, **body}
        return self._request(path, timeout=self.timeout, json=payload)

    def _request(self, path: str, timeout: float, **kwargs) -> dict:
        where = f"{self.cfg.host}:{HTTP_PORT}"
        try:
            with httpx.Client(transport=self._transport, timeout=timeout) as client:
                r = client.post(f"http://{where}{path}", **kwargs)
        except httpx.TransportError as e:
            raise PrinterUnreachable(
                redact(f"Printer HTTP request failed ({where}): {e}", self.cfg),
                hint=(
                    f"Could not reach the printer at {where}. Check that it is on and on the "
                    "same network, and that the IP matches the printer's Settings → Network."
                ),
            ) from None
        if r.status_code >= 400:
            raise PrinterApiError(
                redact(f"Printer returned HTTP {r.status_code} for {path}: {r.text}", self.cfg)[:200],
                hint=self._lan_hint(),
            )
        try:
            data = r.json()
        except ValueError:
            raise PrinterApiError(
                redact(f"Printer sent a non-JSON reply for {path}: {r.text}", self.cfg)[:200],
                hint=self._lan_hint(),
            ) from None
        if not isinstance(data, dict) or data.get("code", 0) != 0:
            raise PrinterApiError(
                redact(f"Printer API error for {path}: {data}", self.cfg)[:200], hint=self._lan_hint()
            )
        return data

    def _lan_hint(self) -> str:
        return redact(
            "Check that the printer is in LAN Only mode and that the serial number and "
            "check code in printer.env are correct.",
            self.cfg,
        )
