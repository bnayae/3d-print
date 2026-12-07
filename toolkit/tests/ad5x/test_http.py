import base64
import json

import httpx
import pytest

from print3d.ad5x.http import HttpClient
from print3d.ad5x.mapping import ToolMapping
from print3d.config import PrinterConfig
from print3d.errors import BadInput, PrinterApiError, PrinterUnreachable

CFG = PrinterConfig(host="10.0.0.5", serial="SN12345", check_code="CC98765")


def four():
    return [ToolMapping(i, i + 1, "PLA", "#FF0000", "#00FF00") for i in range(4)]


def client(handler, cfg=CFG):
    return HttpClient(cfg, transport=httpx.MockTransport(handler))


def ok(request):
    return httpx.Response(200, json={"code": 0, "message": "Success", "detail": {"status": "ready"}})


def test_requests_carry_credentials():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        return ok(request)

    assert client(handler).detail()["detail"] == {"status": "ready"}
    assert seen["url"] == "http://10.0.0.5:8898/detail"
    assert seen["body"]["serialNumber"] == "SN12345"
    assert seen["body"]["checkCode"] == "CC98765"


def test_gcode_list_returns_detail_entries():
    def handler(request):
        return httpx.Response(200, json={"code": 0, "gcodeListDetail": [{"gcodeFileName": "a.3mf"}]})

    assert client(handler).gcode_list() == [{"gcodeFileName": "a.3mf"}]


def test_control_body():
    seen = {}

    def handler(request):
        seen["url"] = request.url.path
        seen["body"] = json.loads(request.content)
        return ok(request)

    client(handler).control("lightControl_cmd", {"status": "open"})
    assert seen["url"] == "/control"
    assert seen["body"]["payload"] == {"cmd": "lightControl_cmd", "args": {"status": "open"}}


def test_api_error_raises():
    def handler(request):
        return httpx.Response(200, json={"code": 1, "message": "x"})

    with pytest.raises(PrinterApiError) as ei:
        client(handler).detail()
    assert "LAN Only" in ei.value.hint


def test_http_error_redacts_secrets():
    def handler(request):
        return httpx.Response(500, text="bad SN12345 / CC98765")

    with pytest.raises(PrinterApiError) as ei:
        client(handler).detail()
    for secret in ("SN12345", "CC98765"):
        assert secret not in str(ei.value)
        assert secret not in ei.value.hint


def test_connect_error_is_unreachable():
    def handler(request):
        raise httpx.ConnectError("boom SN12345", request=request)

    with pytest.raises(PrinterUnreachable) as ei:
        client(handler).detail()
    assert "10.0.0.5:8898" in ei.value.hint
    assert "Settings → Network" in ei.value.hint
    assert "SN12345" not in str(ei.value)


def test_print_gcode_multicolour_body():
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return ok(request)

    client(handler).print_gcode("a.3mf", four())
    body = seen["body"]
    assert body["useMatlStation"] is True
    assert body["gcodeToolCnt"] == 4
    assert body["materialMappings"][0]["slotId"] == 1
    assert body["fileName"] == "a.3mf"
    assert body["levelingBeforePrint"] is True
    assert body["flowCalibration"] is False
    assert body["firstLayerInspection"] is False


def test_print_gcode_single_colour_body():
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return ok(request)

    client(handler).print_gcode("a.3mf", None)
    assert seen["body"]["useMatlStation"] is False
    assert "materialMappings" not in seen["body"]


def test_print_gcode_single_mapping_uses_the_station():
    # fw 3.1.8, 2026-11-26: useMatlStation=false with one IFS mapping printed with NO filament
    # (currentLoadSlot dropped to 0). A one-colour IFS print must use the station like a multi-colour one.
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return ok(request)

    client(handler).print_gcode("a.3mf", [ToolMapping(0, 3, "PLA", "#FF0000", "#FF0000")])
    assert seen["body"]["useMatlStation"] is True
    assert seen["body"]["materialMappings"][0]["slotId"] == 3
    assert seen["body"]["gcodeToolCnt"] == 1


def test_no_host_is_bad_input_before_any_request():
    def handler(request):
        raise AssertionError("request attempted")

    cfg = PrinterConfig(host="", serial="S", check_code="C")
    with pytest.raises(BadInput, match="No printer address configured") as ei:
        client(handler, cfg).detail()
    assert "AD5X_HOST" in str(ei.value) + ei.value.hint


def test_print_gcode_rejects_invalid_mappings():
    m = four()
    m[0].slot_id = 9
    with pytest.raises(BadInput):
        client(ok).print_gcode("a.3mf", m)


def test_upload_headers(tmp_path):
    f = tmp_path / "a.gcode"
    f.write_bytes(b"G28\n")
    seen = {}

    def handler(request):
        seen["headers"] = request.headers
        seen["path"] = request.url.path
        seen["body"] = request.content
        return ok(request)

    client(handler).upload(f, four())
    h = seen["headers"]
    assert seen["path"] == "/uploadGcode"
    assert h["fileSize"] == "4"
    assert h["printNow"] == "false"
    assert h["levelingBeforePrint"] == "true"
    assert h["useMatlStation"] == "true"
    assert h["gcodeToolCnt"] == "4"
    assert h["serialNumber"] == "SN12345"
    assert len(json.loads(base64.b64decode(h["materialMappings"]))) == 4
    assert b'name="gcodeFile"' in seen["body"]


def test_upload_single_colour_headers(tmp_path):
    f = tmp_path / "a.gcode"
    f.write_bytes(b"G28\n")
    seen = {}

    def handler(request):
        seen["headers"] = request.headers
        return ok(request)

    client(handler).upload(f, None, print_now=True)
    assert seen["headers"]["printNow"] == "true"
    assert seen["headers"]["useMatlStation"] == "false"
    assert "materialMappings" not in seen["headers"]


def test_upload_remote_name(tmp_path):
    f = tmp_path / "a.gcode.3mf"
    f.write_bytes(b"G28\n")
    seen = {}

    def handler(request):
        seen["body"] = request.content
        return ok(request)

    client(handler).upload(f, None, remote_name="a-1207-0815.gcode.3mf")
    assert b'filename="a-1207-0815.gcode.3mf"' in seen["body"]


def test_upload_missing_file(tmp_path):
    with pytest.raises(BadInput):
        client(ok).upload(tmp_path / "nope.gcode", None)


def test_missing_credentials(tmp_path):
    cfg = PrinterConfig(host="10.0.0.5", serial="", check_code="")
    c = client(ok, cfg)
    f = tmp_path / "a.gcode"
    f.write_bytes(b"x")
    calls = [
        lambda: c.detail(),
        lambda: c.gcode_list(),
        lambda: c.control("x", {}),
        lambda: c.print_gcode("a", None),
        lambda: c.upload(f, None),
    ]
    for call in calls:
        with pytest.raises(BadInput) as ei:
            call()
        assert "printer.env" in ei.value.hint


def _no_fragment(err, secret):
    text = str(err) + " " + err.hint
    for i in range(len(secret) - 3):
        assert secret[i : i + 4] not in text


@pytest.mark.parametrize("kind", ["http500", "nonjson", "apierror"])
def test_secret_straddling_truncation_point_is_redacted(kind):
    # Place the serial so it straddles char 200 of the *final message* for each path.
    for offset in range(150, 230):
        pad = "x" * offset

        def handler(request, pad=pad):
            if kind == "http500":
                return httpx.Response(500, text=pad + "SN12345 CC98765 tail")
            if kind == "nonjson":
                return httpx.Response(200, text=pad + "SN12345 CC98765 tail")
            return httpx.Response(200, json={"code": 1, "message": pad + "SN12345 CC98765"})

        with pytest.raises(PrinterApiError) as ei:
            client(handler).detail()
        _no_fragment(ei.value, "SN12345")
        _no_fragment(ei.value, "CC98765")


def test_read_error_is_unreachable():
    def handler(request):
        raise httpx.ReadError("dropped SN12345", request=request)

    with pytest.raises(PrinterUnreachable) as ei:
        client(handler).detail()
    assert "10.0.0.5:8898" in ei.value.hint
    assert "Settings → Network" in ei.value.hint
    assert "SN12345" not in str(ei.value)
