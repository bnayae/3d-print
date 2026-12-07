"""MCP server tests. The server lives outside the package, so load it by path."""

import asyncio
import importlib.util
import json
from datetime import datetime
from pathlib import Path

import pytest

from print3d.errors import PrinterUnreachable

SERVER = Path(__file__).resolve().parents[2] / "servers" / "ad5x" / "server.py"

EXPECTED = {
    "printer_status", "ifs_slots", "list_files", "file_tools", "camera_snapshot", "preflight",
    "load_slot", "unload_slot", "cancel_load", "set_slot", "extrude", "home", "set_light",
    "upload", "start_print", "pause", "resume", "cancel", "set_temperature", "level",
    "clear_plate", "send_gcode",
}
ASK = "Ask the user first: explain what it does and why, then wait for OK."
PRINT_START = {"upload", "start_print", "clear_plate"}


@pytest.fixture
def server():
    spec = importlib.util.spec_from_file_location("ad5x_server", SERVER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FakeHttp:
    def __init__(self, files=None):
        self.calls = []
        self.files = files if files is not None else []

    def detail(self):
        return {"detail": {"status": "ready", "matlStationInfo": {"slotInfos": [
            {"slotId": i, "hasFilament": True, "materialName": "PLA", "materialColor": f"#00000{i}"}
            for i in range(1, 5)]}}}

    def gcode_list(self):
        return self.files

    def control(self, cmd, args):
        self.calls.append(("control", cmd, args))
        return {"code": 0}

    def print_gcode(self, file_name, mappings, **kw):
        self.calls.append(("print_gcode", file_name, mappings, kw))
        return {"code": 0}


class FakeTcp:
    def __init__(self):
        self.commands = []

    def run(self, *commands):
        self.commands.extend(commands)
        return ["ok"] * len(commands)


def call(server, name, args=None):
    out = asyncio.run(server.mcp.call_tool(name, args or {}))
    content = out[0] if isinstance(out, tuple) else out
    return "\n".join(c.text for c in content if hasattr(c, "text"))


def tools(server):
    return asyncio.run(server.mcp.list_tools())


def test_tool_names(server):
    assert {t.name for t in tools(server)} == EXPECTED


def test_every_tool_declares_level(server):
    for t in tools(server):
        d = t.description
        assert d.startswith(("[read-only]", "[routine]", "[high-impact]")), t.name
        if t.name in PRINT_START:
            # Starting a print needs no OK (user decision, 2026-12-07); clear_plate
            # still asks when it is used outside a print start.
            assert "no OK needed" in d, t.name
            assert (ASK in d) == (t.name == "clear_plate"), t.name
        elif not d.startswith("[read-only]"):
            assert ASK in d, t.name


def test_import_does_not_touch_printer(server):
    assert server.mcp.name == "ad5x"


def test_start_print_requires_mapping_for_multicolour(server, monkeypatch):
    http = FakeHttp([{"gcodeFileName": "a.gcode.3mf", "gcodeToolCnt": 4}])
    monkeypatch.setattr(server, "_http", lambda: http)
    text = call(server, "start_print", {"file_name": "a.gcode.3mf", "mappings": []})
    assert "mapping" in text.lower()
    assert not any(c[0] == "print_gcode" for c in http.calls)


def test_start_print_unknown_file_points_to_list_files(server, monkeypatch):
    monkeypatch.setattr(server, "_http", lambda: FakeHttp([]))
    text = call(server, "start_print", {"file_name": "nope", "mappings": []})
    assert "list_files" in text


def test_start_print_builds_mappings_from_file_and_slots(server, monkeypatch):
    http = FakeHttp([{
        "gcodeFileName": "a.gcode.3mf", "gcodeToolCnt": 2,
        "gcodeToolDatas": [
            {"toolId": 0, "materialName": "PETG", "materialColor": "#111111"},
            {"toolId": 1, "materialName": "PLA", "materialColor": "#222222"},
        ],
    }])
    monkeypatch.setattr(server, "_http", lambda: http)
    call(server, "start_print", {
        "file_name": "a.gcode.3mf",
        "mappings": [{"tool": 0, "slot": 3}, {"tool": 1, "slot": 1}],
    })
    _, name, maps, kw = http.calls[-1]
    assert [(m.tool_id, m.slot_id, m.material, m.tool_colour, m.slot_colour) for m in maps] == [
        (0, 3, "PETG", "#111111", "#000003"),
        (1, 1, "PLA", "#222222", "#000001"),
    ]
    assert kw == {"leveling": True, "flow_calibration": False, "first_layer_inspection": False}


def _file(tools):
    return [{
        "gcodeFileName": "a.gcode.3mf", "gcodeToolCnt": len(tools),
        "gcodeToolDatas": [
            {"toolId": i, "materialName": m, "materialColor": c} for i, (m, c) in enumerate(tools)
        ],
    }]


class StationHttp(FakeHttp):
    """Slots: 1 = white PLA, 2 = green PLA, 3 = green PETG."""

    def detail(self):
        slots = [("PLA", "#FFFFFF"), ("PLA", "#067749"), ("PETG", "#067749"), ("PLA", "#000000")]
        return {"detail": {"status": "ready", "matlStationInfo": {"slotInfos": [
            {"slotId": i + 1, "hasFilament": True, "materialName": m, "materialColor": c}
            for i, (m, c) in enumerate(slots)]}}}


def test_preflight_tool_fails_on_swapped_mapping(server, monkeypatch):
    # tool 0 is green PLA, tool 1 is white PLA; the mapping swaps them.
    http = StationHttp(_file([("PLA", "#067749"), ("PLA", "#FFFFFF")]))
    monkeypatch.setattr(server, "_http", lambda: http)
    swapped = call(server, "preflight", {
        "file_name": "a.gcode.3mf", "mappings": [{"tool": 0, "slot": 1}, {"tool": 1, "slot": 2}]})
    assert "❌" in swapped and "slot 1 has #FFFFFF PLA but tool 0 needs #067749 PLA" in swapped
    right = call(server, "preflight", {
        "file_name": "a.gcode.3mf", "mappings": [{"tool": 0, "slot": 2}, {"tool": 1, "slot": 1}]})
    assert "Slot 1 (tool 1) | ✅" in right and "Slot 2 (tool 0) | ✅" in right


def test_preflight_tool_fails_on_material_mismatch(server, monkeypatch):
    http = StationHttp(_file([("PLA", "#067749")]))
    monkeypatch.setattr(server, "_http", lambda: http)
    text = call(server, "preflight", {"file_name": "a.gcode.3mf", "mappings": [{"tool": 0, "slot": 3}]})
    assert "slot 3 has #067749 PETG but tool 0 needs #067749 PLA" in text


def test_start_print_single_colour_requires_mapping(server, monkeypatch):
    http = FakeHttp(_file([("PLA", "#000001")]))
    monkeypatch.setattr(server, "_http", lambda: http)
    text = call(server, "start_print", {"file_name": "a.gcode.3mf", "mappings": []})
    assert "mapping" in text.lower() and '"tool"' in text and '"slot"' in text
    assert not any(c[0] == "print_gcode" for c in http.calls)


def test_start_print_single_colour_with_mapping_starts(server, monkeypatch):
    http = FakeHttp(_file([("PLA", "#000002")]))
    monkeypatch.setattr(server, "_http", lambda: http)
    call(server, "start_print", {"file_name": "a.gcode.3mf", "mappings": [{"tool": 0, "slot": 2}]})
    _, _, maps, _ = http.calls[-1]
    assert [(m.tool_id, m.slot_id) for m in maps] == [(0, 2)]


def test_start_print_zero_tools_refused(server, monkeypatch):
    http = FakeHttp([{"gcodeFileName": "a.gcode.3mf", "gcodeToolCnt": 0}])
    monkeypatch.setattr(server, "_http", lambda: http)
    text = call(server, "start_print", {"file_name": "a.gcode.3mf", "mappings": []})
    assert "3dp package" in text and "0 tools" in text
    assert not any(c[0] == "print_gcode" for c in http.calls)


def test_start_print_wrong_mapping_count_is_error_text(server, monkeypatch):
    http = FakeHttp([{"gcodeFileName": "a", "gcodeToolCnt": 2}])
    monkeypatch.setattr(server, "_http", lambda: http)
    text = call(server, "start_print", {"file_name": "a", "mappings": [{"tool": 0, "slot": 1}]})
    assert "2 tool" in text
    assert not any(c[0] == "print_gcode" for c in http.calls)


def test_set_temperature_limits(server, monkeypatch):
    def boom():
        raise AssertionError("I/O attempted")

    monkeypatch.setattr(server, "_tcp", boom)
    assert "300" in call(server, "set_temperature", {"target": "nozzle", "celsius": 301})
    assert "110" in call(server, "set_temperature", {"target": "bed", "celsius": 111})
    assert "nozzle" in call(server, "set_temperature", {"target": "chamber", "celsius": 20})


def test_set_temperature_sends_gcode(server, monkeypatch):
    tcp = FakeTcp()
    monkeypatch.setattr(server, "_tcp", lambda: tcp)
    call(server, "set_temperature", {"target": "nozzle", "celsius": 215})
    call(server, "set_temperature", {"target": "bed", "celsius": 60})
    assert tcp.commands == ["M104 S215", "M140 S60"]


def test_simple_tcp_commands(server, monkeypatch):
    tcp = FakeTcp()
    monkeypatch.setattr(server, "_tcp", lambda: tcp)
    for n in ("pause", "resume", "cancel", "level"):
        call(server, n)
    call(server, "send_gcode", {"command": "M115"})
    assert tcp.commands == ["M25", "M24", "M26", "G29", "M115"]


def test_http_commands(server, monkeypatch):
    http = FakeHttp()
    monkeypatch.setattr(server, "_http", lambda: http)
    call(server, "set_light", {"on": True})
    call(server, "set_light", {"on": False})
    call(server, "home")
    call(server, "extrude", {"mm": 10})
    call(server, "clear_plate")
    assert http.calls == [
        ("control", "lightControl_cmd", {"status": "open"}),
        ("control", "lightControl_cmd", {"status": "close"}),
        ("control", "homingCtrl_cmd", {}),
        ("control", "extrudeCtrl_cmd", {"axis": "E", "delta": 10}),
        ("control", "stateCtrl_cmd", {"action": "setClearPlatform"}),
    ]


def test_extrude_limits(server, monkeypatch):
    http = FakeHttp()
    monkeypatch.setattr(server, "_http", lambda: http)
    assert "50" in call(server, "extrude", {"mm": 51})
    assert "50" in call(server, "extrude", {"mm": -51})
    assert http.calls == []


def test_read_tools(server, monkeypatch):
    http = FakeHttp([{"gcodeFileName": "a", "gcodeToolCnt": 1,
                      "gcodeToolDatas": [{"toolId": 0, "materialName": "PLA", "materialColor": "#fff"}]}])
    monkeypatch.setattr(server, "_http", lambda: http)
    slots = json.loads(call(server, "ifs_slots"))
    assert slots[0] == {"slot": 1, "has_filament": True, "material": "PLA", "colour": "#000001"}
    assert "a" in call(server, "list_files")
    assert "PLA" in call(server, "file_tools", {"file_name": "a"})
    assert "list_files" in call(server, "file_tools", {"file_name": "zzz"})


def test_preflight_tool_returns_table(server, monkeypatch):
    http = FakeHttp([{"gcodeFileName": "a", "gcodeToolCnt": 1,
                      "gcodeToolDatas": [{"toolId": 0, "materialName": "PLA", "materialColor": "#000001"}]}])
    monkeypatch.setattr(server, "_http", lambda: http)
    text = call(server, "preflight", {"file_name": "a", "mappings": [{"tool": 0, "slot": 1}]})
    assert "Every tool mapped" in text


def test_errors_are_user_messages(server, monkeypatch):
    class Down:
        def run(self, *c):
            raise PrinterUnreachable("no route", hint="Is the printer on and on the same Wi-Fi?")

    monkeypatch.setattr(server, "_tcp", lambda: Down())
    text = call(server, "pause")
    assert "Is the printer on and on the same Wi-Fi?" in text
    assert "Traceback" not in text


def test_errors_are_redacted(server, monkeypatch):
    from print3d.config import PrinterConfig

    monkeypatch.setattr(server, "_cfg", lambda: PrinterConfig("h", "SERIAL123", "CODE456"))

    class Down:
        def run(self, *c):
            raise PrinterUnreachable("bad SERIAL123", hint="code CODE456")

    monkeypatch.setattr(server, "_tcp", lambda: Down())
    text = call(server, "pause")
    assert "SERIAL123" not in text and "CODE456" not in text


def test_level_marked_unverified(server):
    d = {t.name: t.description for t in tools(server)}
    assert "unverified on firmware 3.1.8" in d["level"]


def _cfg_with(server, monkeypatch, creds=True):
    from print3d.config import PrinterConfig

    cfg = PrinterConfig("h", "SERIAL123" if creds else "", "CODE456" if creds else "")
    monkeypatch.setattr(server, "_cfg", lambda: cfg)


def test_printer_status_without_creds_returns_tcp_data(server, monkeypatch):
    _cfg_with(server, monkeypatch, creds=False)
    tcp = FakeTcp()
    monkeypatch.setattr(server, "_tcp", lambda: tcp)
    monkeypatch.setattr(server, "_http", lambda: pytest.fail("HTTP used without creds"))
    text = call(server, "printer_status")
    assert tcp.commands == ["M115", "M105", "M119", "M27"]
    assert "temperatures" in text and "detail unavailable" in text


def test_printer_status_with_creds_includes_detail(server, monkeypatch):
    _cfg_with(server, monkeypatch)
    monkeypatch.setattr(server, "_tcp", lambda: FakeTcp())
    monkeypatch.setattr(server, "_http", lambda: FakeHttp())
    text = call(server, "printer_status")
    assert "temperatures" in text and '"status": "ready"' in text


def test_printer_status_keeps_tcp_when_detail_fails(server, monkeypatch):
    _cfg_with(server, monkeypatch)
    monkeypatch.setattr(server, "_tcp", lambda: FakeTcp())

    class Bad:
        def detail(self):
            raise PrinterUnreachable("x", hint="HTTP is down")

    monkeypatch.setattr(server, "_http", lambda: Bad())
    text = call(server, "printer_status")
    assert "temperatures" in text and "detail unavailable: HTTP is down" in text


def test_success_results_are_redacted(server, monkeypatch):
    _cfg_with(server, monkeypatch)

    class Leaky(FakeTcp):
        def run(self, *commands):
            return ["serial SERIAL123 code CODE456"] * len(commands)

    class LeakyHttp(FakeHttp):
        def detail(self):
            return {"detail": {"sn": "SERIAL123"}}

        def gcode_list(self):
            return [{"gcodeFileName": "CODE456"}]

    monkeypatch.setattr(server, "_tcp", lambda: Leaky())
    monkeypatch.setattr(server, "_http", lambda: LeakyHttp())
    for name, args in [("printer_status", {}), ("pause", {}), ("list_files", {}),
                       ("send_gcode", {"command": "M115"})]:
        text = call(server, name, args)
        assert "SERIAL123" not in text and "CODE456" not in text, name


REFUSED = [
    "M104 S999", "m109 S301", "M140 S111", "M190 S500", "M104 S200", "~M104 S999",
    "~ M104 S999", "M104S999", "M104 T0S999", "M104 S+999", "M104 S1e3", "M104 S200 S999",
    "M109 R999", "N10 M104 S999", "M0104 S999", "M104 S200*77", "  M140 S60", "M 104 S999",
    "/M104 S300", "N1 N2 M104 S300", "M303 E0 S280", "M141 S60", "M191 S60", "M568 P0 S300",
    "SET_HEATER_TEMPERATURE HEATER=extruder TARGET=350", "M105;M104 S200", "M105 ; hi",
    "M115\nM105", "M105\rM105", "G28 *71", "M105*20", "M1050", "G29", "M600", "G1 X10 G1 Y10",
    "G1 X1 M104 S300", "M105 foo", "", "~", "N M105",
    # Non-ASCII look-alikes: int() reads Arabic-Indic digits as 105, the Kelvin sign folds to k.
    "M١٠٥", "M1٠٥", "G1 K10", "N١ M105",
    # Absurdly long numbers: int() would raise ValueError instead of a clean refusal.
    "M" + "0" * 5000 + "105", "N" + "9" * 5000 + " M105",
]


@pytest.mark.parametrize("cmd", REFUSED)
def test_send_gcode_refuses_everything_off_the_allow_list(server, monkeypatch, cmd):
    monkeypatch.setattr(server, "_tcp", lambda: pytest.fail("I/O attempted"))
    text = call(server, "send_gcode", {"command": cmd})
    assert "set_temperature" in text and "dedicated tools" in text


@pytest.mark.parametrize("cmd", [
    "M105", "G28", "G1 X10 Y10 F3000", "~M115", "m0105", "N5 M114", "~N5 G0 X-1.5 Y+2",
    "G92 E0", "M106 S128", "M18", "G90", "M27",
])
def test_send_gcode_passes_allow_listed_commands(server, monkeypatch, cmd):
    tcp = FakeTcp()
    monkeypatch.setattr(server, "_tcp", lambda: tcp)
    call(server, "send_gcode", {"command": cmd})
    assert tcp.commands == [cmd]


def test_send_gcode_description_mentions_allow_list(server):
    d = {t.name: t.description for t in tools(server)}["send_gcode"]
    assert "set_temperature" in d and "allow" in d.lower()


class SlowListingHttp(FakeHttp):
    """The AD5X lists a new file a moment after the upload returns (seen on fw 3.1.8)."""

    def __init__(self, appear_after, files=None):
        super().__init__(list(files or []))
        self.polls, self.appear_after, self.sent = 0, appear_after, None

    def upload(self, path, mappings, remote_name=None):
        self.sent = remote_name or path.name
        self.calls.append(("upload", path.name, self.sent))

    def gcode_list(self):
        if self.sent is None:  # the name check before the upload
            return self.files
        self.polls += 1
        new = [{"gcodeFileName": self.sent, "gcodeToolCnt": 1}] if self.polls >= self.appear_after else []
        return new + self.files


def _upload(server, monkeypatch, tmp_path, http, name="hat.gcode.3mf"):
    monkeypatch.setattr(server, "_http", lambda: http)
    monkeypatch.setattr(server, "_sleep", lambda s: None)
    monkeypatch.setattr(server, "_now", lambda: datetime(2026, 12, 7, 8, 15))
    f = tmp_path / name; f.write_bytes(b"x")
    return call(server, "upload", {"local_path": str(f)})


def test_upload_waits_until_printer_lists_the_file(server, monkeypatch, tmp_path):
    http = SlowListingHttp(appear_after=3)
    text = _upload(server, monkeypatch, tmp_path, http)
    assert http.polls == 3 and "ready" in text and "1 tool" in text


def test_upload_says_when_file_is_not_listed_yet(server, monkeypatch, tmp_path):
    http = SlowListingHttp(appear_after=10**6)
    text = _upload(server, monkeypatch, tmp_path, http)
    assert "has not listed it yet" in text and "list_files" in text


def test_upload_always_sends_a_fresh_name(server, monkeypatch, tmp_path):
    # Re-sending or re-printing a name the printer already holds hung it on
    # "uploading/unpacking file" (2026-11-29, 12-03, 12-07); a new name always worked.
    http = SlowListingHttp(appear_after=1)
    text = _upload(server, monkeypatch, tmp_path, http)
    assert http.sent == "hat-1207-0815.gcode.3mf"
    assert "hat-1207-0815.gcode.3mf" in text and "start_print" in text


def test_upload_avoids_a_fresh_name_already_taken(server, monkeypatch, tmp_path):
    taken = [{"gcodeFileName": "hat-1207-0815.gcode.3mf"}, {"gcodeFileName": "hat-1207-0815-2.gcode.3mf"}]
    http = SlowListingHttp(appear_after=1, files=taken)
    _upload(server, monkeypatch, tmp_path, http)
    assert http.sent == "hat-1207-0815-3.gcode.3mf"


def test_upload_name_without_extension(server, monkeypatch, tmp_path):
    http = SlowListingHttp(appear_after=1)
    _upload(server, monkeypatch, tmp_path, http, name="plain")
    assert http.sent == "plain-1207-0815"
