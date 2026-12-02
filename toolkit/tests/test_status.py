import json

import httpx

from print3d.ad5x.http import HttpClient
from print3d.config import PrinterConfig
from print3d.status import parse_status, read_status

CFG = PrinterConfig(host="10.0.0.5", serial="SN12345", check_code="CC98765")
AT = "2026-12-02T14:03:11"

PRINTING = {
    "status": "printing", "printProgress": 0.41, "printLayer": 30, "targetPrintLayer": 123,
    "printDuration": 2400, "estimatedTime": 540, "rightTemp": 218, "rightTargetTemp": 220,
    "platTemp": 60, "platTargetTemp": 60, "printFileName": "hat.gcode.3mf", "errorCode": "",
    "matlStationInfo": {"currentSlot": 2, "slotInfos": [
        {"slotId": 1, "hasFilament": True, "materialName": "PLA", "materialColor": "#FFFFFF"}]},
}


def test_printing_fields():
    s = parse_status(PRINTING, AT)
    assert s["reachable"] is True and s["state"] == "printing" and s["checked_at"] == AT
    assert s["progress"] == 0.41 and s["layer"] == 30 and s["layers"] == 123
    assert s["elapsed_s"] == 2400 and s["remaining_s"] == 540
    assert s["nozzle"] == [218, 220] and s["bed"] == [60, 60]
    assert s["error"] is None and s["file"] == "hat.gcode.3mf" and s["active_slot"] == 2
    assert s["slots"][0] == {"slot": 1, "colour": "#FFFFFF", "material": "PLA", "has_filament": True}


def test_progress_percent_normalised():
    assert parse_status({**PRINTING, "printProgress": 41}, AT)["progress"] == 0.41


def test_remaining_estimated_when_missing():
    d = {k: v for k, v in PRINTING.items() if k != "estimatedTime"}
    s = parse_status({**d, "printDuration": 600, "printProgress": 0.5}, AT)
    assert s["remaining_s"] == 600


def test_state_names():
    names = {"pause": "paused", "cancel": "cancelled", "completed": "completed",
             "ready": "ready", "weird": "unknown"}
    for raw, want in names.items():
        assert parse_status({"status": raw}, AT)["state"] == want


def test_error_code():
    assert parse_status({"status": "error", "errorCode": "E0103"}, AT)["error"] == "E0103"
    assert parse_status({"status": "ready", "errorCode": "0"}, AT)["error"] is None
    assert parse_status({"status": "ready", "errorCode": ""}, AT)["error"] is None


def test_missing_fields_left_out():
    s = parse_status({"status": "ready"}, AT)
    assert not {"layers", "remaining_s", "file"} & s.keys()


def test_active_slot_hidden_before_layer_one():
    s = parse_status({**PRINTING, "printLayer": 0}, AT)
    assert s["active_slot"] is None


def test_unreachable():
    def handler(request):
        raise httpx.ConnectError("no route", request=request)

    s = read_status(CFG, HttpClient(CFG, transport=httpx.MockTransport(handler)))
    assert s["reachable"] is False and s["state"] == "unknown" and s["reason"]


def test_no_secrets():
    def handler(request):
        return httpx.Response(200, json={"code": 0, "detail": {**PRINTING, "note": "SN12345 CC98765"}})

    text = json.dumps(read_status(CFG, HttpClient(CFG, transport=httpx.MockTransport(handler))))
    assert "SN12345" not in text and "CC98765" not in text


def test_no_credentials_is_unreachable():
    s = read_status(PrinterConfig(host="10.0.0.5", serial="", check_code=""))
    assert s["reachable"] is False and "serial" in s["reason"]
