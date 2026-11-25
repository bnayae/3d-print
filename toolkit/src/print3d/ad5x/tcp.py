"""AD5X TCP control session (port 8899): acquire control, run commands, always release."""

from __future__ import annotations

import errno
import socket

from print3d.config import PrinterConfig, redact
from print3d.errors import ControlRefused, PrinterUnreachable

TCP_PORT = 8899


class TcpSession:
    def __init__(self, cfg: PrinterConfig, timeout: float = 8.0, port: int = TCP_PORT):
        self.cfg = cfg
        self.timeout = timeout
        self.port = port

    def run(self, *commands: str) -> list[str]:
        """Open a control session, run commands one at a time, release control."""
        self.cfg.require_host()
        try:
            return self._run(commands)
        except OSError as e:  # includes socket.timeout
            raise self._unreachable(e) from None

    def _run(self, commands: tuple[str, ...]) -> list[str]:
        replies: list[str] = []
        with socket.create_connection((self.cfg.host, self.port), timeout=self.timeout) as s:
            login = self._send(s, "M601 S1")
            if "Control Success" not in login:
                raise ControlRefused(
                    "The printer refused control.",
                    hint=(
                        "The printer is probably busy with another app (FlashPrint, Orca, or the phone app) "
                        "that is connected to it. Close that app and try again."
                    ),
                )
            try:
                for cmd in commands:
                    replies.append(self._send(s, cmd))
            finally:
                try:
                    self._send(s, "M602")
                except OSError:
                    pass
        return replies

    @staticmethod
    def _send(s: socket.socket, cmd: str) -> str:
        s.sendall(f"~{cmd.lstrip('~')}\r\n".encode())
        buf = b""
        while not buf.rstrip().endswith(b"ok"):
            chunk = s.recv(4096)
            if not chunk:
                raise ConnectionError(f"Printer closed the connection during {cmd.lstrip('~')}")
            buf += chunk
        return buf.decode(errors="replace").strip()

    def _unreachable(self, e: OSError) -> PrinterUnreachable:
        where = f"{self.cfg.host}:{self.port}"
        hint = (
            f"Could not reach the printer at {where}. Check that it is on and on the "
            "same network, and that the IP matches the printer's Settings → Network."
        )
        if e.errno in (errno.EHOSTUNREACH, 65) or "No route to host" in str(e):
            hint += (
                " If it is on and reachable from other devices, allow Claude under "
                "System Settings → Privacy & Security → Local Network."
            )
        return PrinterUnreachable(
            redact(f"Printer connection failed ({where}): {e}", self.cfg), hint=hint
        )
