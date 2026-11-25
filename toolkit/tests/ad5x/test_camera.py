import httpx
import pytest

from print3d.ad5x.camera import snapshot
from print3d.config import PrinterConfig
from print3d.errors import PrinterApiError, PrinterUnreachable

CFG = PrinterConfig(host="10.0.0.5", serial="S", check_code="C")


def transport(body: bytes, seen=None):
    def handler(request):
        if seen is not None:
            seen.append(str(request.url))
        return httpx.Response(200, content=body)

    return httpx.MockTransport(handler)


def test_snapshot_extracts_first_jpeg():
    seen = []
    body = b"--x\r\n" + b"\xff\xd8abc\xff\xd9" + b"junk"
    assert snapshot(CFG, transport=transport(body, seen)) == b"\xff\xd8abc\xff\xd9"
    assert seen == ["http://10.0.0.5:8080/?action=stream"]


def test_snapshot_no_frame_raises():
    with pytest.raises(PrinterApiError):
        snapshot(CFG, transport=transport(b"no jpeg here"))


def test_snapshot_incomplete_frame_raises():
    with pytest.raises(PrinterApiError):
        snapshot(CFG, transport=transport(b"--x\r\n\xff\xd8abc"))


def test_snapshot_unreachable():
    def boom(request):
        raise httpx.ConnectError("refused")

    with pytest.raises(PrinterUnreachable) as e:
        snapshot(CFG, transport=httpx.MockTransport(boom))
    assert "10.0.0.5:8080" in str(e.value)
    assert "camera" in e.value.hint.lower()


def test_snapshot_stops_after_5mb():
    big = b"\xff\xd8" + b"a" * (6 * 1024 * 1024)  # never closes
    with pytest.raises(PrinterApiError):
        snapshot(CFG, transport=transport(big))


def test_snapshot_frame_split_across_chunks_mid_marker():
    def chunks():
        yield b"..\xff"
        yield b"\xd8abc\xff"
        yield b"\xd9junk"

    t = httpx.MockTransport(lambda request: httpx.Response(200, content=chunks()))
    assert snapshot(CFG, transport=t) == b"\xff\xd8abc\xff\xd9"


def test_snapshot_without_host_is_bad_input():
    from print3d.errors import BadInput

    with pytest.raises(BadInput, match="No printer address configured"):
        snapshot(PrinterConfig(host="", serial="", check_code=""), transport=transport(b""))
