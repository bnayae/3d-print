import socket

import pytest
from fakes import DROP, FakeTcpPrinter

from print3d.ad5x.tcp import TcpSession
from print3d.config import PrinterConfig
from print3d.errors import ControlRefused, PrinterUnreachable


def cfg_for(fake):
    return PrinterConfig(fake.host, "SERSECRET", "CCSECRET")


def test_tcp_runs_commands_in_session():
    with FakeTcpPrinter() as fake:
        replies = TcpSession(cfg_for(fake), port=fake.port).run("M105")
        assert fake.commands == ["~M601 S1", "~M105", "~M602"]
    assert len(replies) == 1


def test_tcp_refused_control_message():
    with FakeTcpPrinter({"M601 S1": "Control failed.\r\nok"}) as fake:
        with pytest.raises(ControlRefused) as ei:
            TcpSession(cfg_for(fake), port=fake.port).run("M105")
        assert "another app" in ei.value.hint
        assert "~M602" not in fake.commands  # never acquired


def test_tcp_releases_on_error():
    def script(cmd):
        if cmd == "M105":
            return None  # printer goes silent
        return "Control Success.\r\nok" if cmd == "M601 S1" else "ok"

    with FakeTcpPrinter(script) as fake:
        with pytest.raises(PrinterUnreachable):
            TcpSession(cfg_for(fake), port=fake.port, timeout=0.3).run("M105")
        assert "~M602" in fake.commands


def test_tcp_unreachable_message():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    cfg = PrinterConfig("127.0.0.1", "", "")
    with pytest.raises(PrinterUnreachable) as ei:
        TcpSession(cfg, port=port).run("M105")
    assert "127.0.0.1" in ei.value.hint
    assert "Settings → Network" in ei.value.hint


def test_tcp_no_route_hint(monkeypatch):
    def boom(*a, **k):
        raise OSError(65, "No route to host")

    monkeypatch.setattr(socket, "create_connection", boom)
    with pytest.raises(PrinterUnreachable) as ei:
        TcpSession(PrinterConfig("10.0.0.9", "", "")).run("M105")
    assert "Local Network" in ei.value.hint
    assert "Claude" in ei.value.hint


def test_secrets_not_in_errors():
    with FakeTcpPrinter({"M601 S1": "Control failed SERSECRET\r\nok"}) as fake:
        with pytest.raises(ControlRefused) as ei:
            TcpSession(cfg_for(fake), port=fake.port).run("M105")
    assert "SERSECRET" not in str(ei.value) + ei.value.hint


def test_tcp_connection_dropped_mid_session():
    with FakeTcpPrinter({"M105": DROP}) as fake:
        with pytest.raises(PrinterUnreachable) as ei:
            TcpSession(cfg_for(fake), port=fake.port).run("M105")
        assert "closed the connection" in str(ei.value)
        assert "Settings → Network" in ei.value.hint


def test_tcp_without_host_is_bad_input():
    from print3d.errors import BadInput

    with pytest.raises(BadInput, match="No printer address configured"):
        TcpSession(PrinterConfig("", "S", "C")).run("M105")
