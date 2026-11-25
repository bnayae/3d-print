"""AD5X camera: grab one JPEG frame from the MJPEG stream (port 8080, no auth)."""

from __future__ import annotations

import httpx

from print3d.config import PrinterConfig
from print3d.errors import PrinterApiError, PrinterUnreachable

CAMERA_PORT = 8080
CAMERA_PATH = "/?action=stream"
MAX_BYTES = 5 * 1024 * 1024
_SOI = b"\xff\xd8"
_EOI = b"\xff\xd9"


def _first_jpeg(buf: bytes) -> bytes | None:
    start = buf.find(_SOI)
    if start < 0:
        return None
    end = buf.find(_EOI, start + 2)
    return None if end < 0 else buf[start : end + 2]


def snapshot(
    cfg: PrinterConfig, timeout: float = 8.0, transport: httpx.BaseTransport | None = None
) -> bytes:
    """Return the first complete JPEG frame (SOI..EOI) from the camera stream."""
    cfg.require_host()
    where = f"{cfg.host}:{CAMERA_PORT}"
    buf = b""
    try:
        with httpx.Client(transport=transport, timeout=timeout) as client:
            with client.stream("GET", f"http://{where}{CAMERA_PATH}") as r:
                for chunk in r.iter_bytes():
                    buf += chunk
                    frame = _first_jpeg(buf)
                    if frame is not None:
                        return frame
                    if len(buf) > MAX_BYTES:
                        break
    except httpx.TransportError as e:
        raise PrinterUnreachable(
            f"Camera request failed ({where}): {e}",
            hint=(
                f"Could not reach the camera at {where}. Check that the printer is on and that "
                "the camera is enabled on the printer's screen."
            ),
        ) from None
    raise PrinterApiError(
        f"No JPEG frame in the first {MAX_BYTES // (1024 * 1024)} MB of the camera stream ({where}).",
        hint="Check that the camera is enabled and not in use by another viewer, then retry.",
    )
