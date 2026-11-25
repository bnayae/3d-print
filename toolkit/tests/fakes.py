"""Shared test doubles. FakeTcpPrinter is a threaded fake of the AD5X TCP port."""

from __future__ import annotations

import socket
import threading
from typing import Callable, Mapping

Replies = Mapping[str, str] | Callable[[str], "str | object | None"]

DROP = object()  # reply sentinel: close the connection instead of replying

DEFAULT_REPLIES = {"M601 S1": "Control Success.\r\nok"}


class FakeTcpPrinter:
    """Context manager: listens on localhost, records commands, scripts replies.

    `replies` is a mapping command -> reply, or a callable command -> reply.
    A command is the received line without the trailing CRLF (leading `~` kept).
    A missing mapping entry gets "CMD <cmd> Received.\\r\\nok"; a callable
    returning None sends no reply at all (the client will time out).
    """

    def __init__(self, replies: Replies | None = None):
        self._replies = replies
        self.commands: list[str] = []
        self.host = "127.0.0.1"
        self.port = 0
        self._server: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._conns: list[socket.socket] = []

    def _reply_for(self, line: str):
        cmd = line.lstrip("~")
        if callable(self._replies):
            return self._replies(cmd)
        table = {**DEFAULT_REPLIES, **(self._replies or {})}
        return table.get(cmd, f"CMD {cmd} Received.\r\nok")

    def _serve(self) -> None:
        assert self._server is not None
        while True:
            try:
                conn, _ = self._server.accept()
            except OSError:
                return
            self._conns.append(conn)
            threading.Thread(target=self._handle, args=(conn,), daemon=True).start()

    def _handle(self, conn: socket.socket) -> None:
        buf = b""
        try:
            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    return
                buf += chunk
                while b"\r\n" in buf:
                    raw, buf = buf.split(b"\r\n", 1)
                    line = raw.decode()
                    self.commands.append(line)
                    reply = self._reply_for(line)
                    if reply is DROP:
                        conn.close()
                        return
                    if reply is not None:
                        conn.sendall(reply.encode() + b"\r\n")
        except OSError:
            return

    def __enter__(self) -> "FakeTcpPrinter":
        self._server = socket.socket()
        self._server.bind((self.host, 0))
        self._server.listen()
        self.port = self._server.getsockname()[1]
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        assert self._server is not None
        self._server.close()
        for c in self._conns:
            try:
                c.close()
            except OSError:
                pass
        if self._thread:
            self._thread.join(timeout=2)
