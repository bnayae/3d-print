import json

import pytest

from print3d import cli
from print3d.errors import BadInput
from print3d.panestate import STAGES, read_state, set_state, state_path


@pytest.fixture
def xdg(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    return tmp_path / "state"


@pytest.fixture
def proj(tmp_path):
    p = tmp_path / "hat"
    p.mkdir()
    return p


def test_path_uses_xdg(xdg):
    assert state_path() == xdg / "3d-print" / "pane.json"


def test_stages_in_order():
    assert STAGES == ("idea", "model", "size", "slice", "ready", "printing", "feedback")


def test_set_then_merge(xdg, proj):
    set_state(proj, stage="size")
    s = set_state(proj, todo={"who": "user", "text": "בחר גודל", "reply": None})
    assert s["stage"] == "size" and s["todo"]["text"] == "בחר גודל" and s["updated_at"]
    assert read_state() == s


def test_new_project_resets(xdg, proj, tmp_path):
    set_state(proj, stage="ready")
    other = tmp_path / "coin"
    other.mkdir()
    s = set_state(other)
    assert "stage" not in s and s["project"] == str(other)


def test_title_from_spec(xdg, proj):
    (proj / "SPEC.md").write_text("# כובע המיון\n\n## Goal\n", encoding="utf-8")
    assert set_state(proj)["title"] == "כובע המיון"


def test_title_defaults_to_folder(xdg, proj):
    assert set_state(proj)["title"] == "hat"


def test_bad_stage_rejected(xdg, proj):
    with pytest.raises(BadInput):
        set_state(proj, stage="done")


def test_bad_todo_rejected(xdg, proj):
    with pytest.raises(BadInput):
        set_state(proj, todo={"who": "robot", "text": "x", "reply": None})


def test_views_found(xdg, proj):
    assert set_state(proj)["views"] is None
    (proj / "preview" / "pane").mkdir(parents=True)
    (proj / "preview" / "pane" / "views.json").write_text("{}")
    assert set_state(proj)["views"] == str(proj / "preview" / "pane" / "views.json")


def test_read_state_missing(xdg):
    assert read_state() is None


def test_cli_where_and_set(xdg, proj, capsys):
    code = cli.main(["pane", "set", "--project", str(proj), "--stage", "ready",
                     "--todo-user", "השב הדפס", "--todo-reply", "הדפס", "--build", str(proj / "print" / "build.json")])
    assert code == 0
    capsys.readouterr()
    s = json.loads(state_path().read_text(encoding="utf-8"))
    assert s["todo"] == {"who": "user", "text": "השב הדפס", "reply": "הדפס"}
    assert s["build"] == str(proj / "print" / "build.json")
    assert cli.main(["pane", "where"]) == 0
    assert json.loads(capsys.readouterr().out)["outputs"]["path"] == str(state_path())


def test_cli_todo_none_and_show(xdg, proj, capsys):
    cli.main(["pane", "set", "--project", str(proj), "--todo-claude", "חותך"])
    cli.main(["pane", "set", "--project", str(proj), "--todo-none"])
    capsys.readouterr()
    cli.main(["pane", "show"])
    assert json.loads(capsys.readouterr().out)["outputs"]["todo"] == {"who": "none", "text": "", "reply": None}
