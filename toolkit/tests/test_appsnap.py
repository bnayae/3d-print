import json

import pytest

from print3d import appsnap, cli
from print3d.appsnap import app_set, app_where, snapshot


@pytest.fixture
def homes(tmp_path, monkeypatch):
    monkeypatch.setenv("PRINT3D_HOME", str(tmp_path / "cfg"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    app = tmp_path / "app"
    app.mkdir()
    (app / "index.html").write_text("<!DOCTYPE html>")
    (app / "logic.js").write_text("export {}")
    monkeypatch.setattr(appsnap, "APP_DIR", app)
    return tmp_path


def run(capsys, *argv):
    code = cli.main([str(a) for a in argv])
    return code, json.loads(capsys.readouterr().out)


PANE = {
    "project": "/Users/x/p", "title": "כובע", "views": None, "stage": "printing",
    "todo": {"who": "user", "text": "נקה את המשטח", "reply": "כן"},
    "viewer_url": "file:///x/viewer.html", "build": "/Users/x/p/print/build.json",
    "updated_at": "2026-12-03T10:00:00",
}
BUILD = {"seconds": 3600, "total_g": 12.5, "used_g": [10, 2.5], "colours": ["#FFFFFF", "#161616"],
         "mapping": [{"tool": 0, "slot": 1}], "project": "/Users/x/p/print/hat.3mf",
         "package": "/Users/x/p/print/hat.gcode.3mf"}
STATUS = {"reachable": True, "state": "printing", "checked_at": "2026-12-03T10:00:01", "progress": 0.4,
          "file": "/data/hat.gcode.3mf", "slots": []}


def test_snapshot_drops_paths_and_non_https_viewer():
    s = snapshot(PANE, BUILD, STATUS)
    assert s["pane"] == {"title": "כובע", "stage": "printing", "todo": {"who": "user", "text": "נקה את המשטח"}}
    assert s["build"] == {"seconds": 3600, "total_g": 12.5, "colours": ["#FFFFFF", "#161616"],
                          "mapping": [{"tool": 0, "slot": 1}]}
    assert s["status"]["file"] == "hat.gcode.3mf"
    assert s["status"]["progress"] == 0.4
    assert "/Users/" not in json.dumps(s)


def test_snapshot_keeps_https_viewer():
    s = snapshot({**PANE, "viewer_url": "https://claude.ai/artifact/abc"}, None, None)
    assert s["pane"]["viewer_url"] == "https://claude.ai/artifact/abc"


def test_snapshot_empty():
    assert snapshot(None, None, None) == {"pane": None, "build": None, "status": None}


def test_app_where_without_config(homes):
    w = app_where()
    assert w["url"] is None and w["slug"] is None and w["stale"] is True


def test_app_set_then_where_not_stale(homes):
    app_set("slug-1", "https://claude.ai/artifact/slug-1")
    assert app_where() == {"url": "https://claude.ai/artifact/slug-1", "slug": "slug-1", "stale": False}
    assert (homes / "cfg" / "app.json").is_file()


def test_app_where_stale_after_edit(homes):
    app_set("slug-1", "https://claude.ai/artifact/slug-1")
    (homes / "app" / "logic.js").write_text("export const x = 1")
    assert app_where()["stale"] is True


def test_app_set_refuses_non_https(homes):
    with pytest.raises(Exception):
        app_set("s", "http://example.com")


def test_cli_app_snapshot_without_status_never_polls(homes, capsys, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("polled the printer")
    monkeypatch.setattr(cli.status, "read_status", boom)
    code, out = run(capsys, "app", "snapshot")
    assert out["ok"] is True
    assert out["outputs"] == {"pane": None, "build": None, "status": None}


def test_cli_app_snapshot_reads_pane_and_build(homes, capsys, tmp_path, monkeypatch):
    proj = tmp_path / "hat"
    (proj / "print").mkdir(parents=True)
    (proj / "print" / "build.json").write_text(json.dumps(BUILD))
    run(capsys, "pane", "set", "--project", proj, "--stage", "ready", "--build", proj / "print" / "build.json")
    monkeypatch.setattr(cli.status, "read_status", lambda cfg: {**STATUS, "reachable": False, "state": "offline"})
    code, out = run(capsys, "app", "snapshot", "--status")
    assert out["outputs"]["pane"]["stage"] == "ready"
    assert out["outputs"]["build"]["seconds"] == 3600
    assert out["outputs"]["status"]["reachable"] is False


def test_app_where_without_app_files_is_stale_not_an_error(homes, monkeypatch):
    app_set("slug-1", "https://claude.ai/artifact/slug-1")
    monkeypatch.setattr(appsnap, "APP_DIR", homes / "missing")
    assert app_where()["stale"] is True


def test_snapshot_drops_reason_and_checked_at():
    s = snapshot(None, None, {"reachable": False, "state": "offline", "checked_at": "t",
                              "reason": "Could not reach the printer at 192.168.1.20:8898"})
    assert s["status"] == {"reachable": False, "state": "offline"}
