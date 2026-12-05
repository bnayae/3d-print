import json

import pytest

from print3d import cli
from print3d.environment import BEGIN, END, upsert_block


@pytest.fixture
def env(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("PRINT3D_HOME", str(home))
    monkeypatch.setenv("PROJECTS_DIR", str(tmp_path / "projects"))
    monkeypatch.setenv("ORCA_SLICER", str(tmp_path / "missing-orca"))
    monkeypatch.setenv("SOLIDCRAFT_CLI", str(tmp_path / "missing-solidcraft"))
    return tmp_path


def run(capsys, *argv):
    code = cli.main([str(a) for a in argv])
    return code, json.loads(capsys.readouterr().out)


def checks(envelope):
    return {c["name"]: c for c in envelope["outputs"]["checks"]}


def test_upsert_block_adds_then_replaces_and_keeps_user_text(tmp_path):
    p = tmp_path / "CLAUDE.md"
    upsert_block(p, "rules v1")
    assert BEGIN in p.read_text() and "rules v1" in p.read_text()
    p.write_text("# Mine\n\n" + p.read_text() + "\nafter\n")
    upsert_block(p, "rules v2")
    text = p.read_text()
    assert text.startswith("# Mine") and text.rstrip().endswith("after")
    assert "rules v2" in text and "rules v1" not in text and text.count(END) == 1


def test_env_check_reports_without_writing(env, capsys):
    code, out = run(capsys, "env", "--check")
    assert code == 0
    c = checks(out)
    assert not c["projects folder"]["ok"] and not (env / "projects").exists()
    assert not c["printer config"]["ok"] and c["printer config"]["fix"]
    assert not c["OrcaSlicer"]["ok"]
    assert not c["user profile"]["ok"]
    assert out["outputs"]["written"] == []


def test_env_writes_folder_claude_md_and_gitignore(env, capsys):
    (env / "home" / "printer.env").write_text("AD5X_HOST=1.2.3.4\nAD5X_SERIAL=SECRETSERIAL\nAD5X_CHECK_CODE=SECRETCODE\n")
    code, out = run(capsys, "env")
    assert code == 0
    root = env / "projects"
    claude = (root / "CLAUDE.md").read_text(encoding="utf-8")
    assert BEGIN in claude and "SPEC.md" in claude and "user.md" in claude and "_private/" in claude
    assert "_private/" in (root / ".gitignore").read_text().splitlines()
    c = checks(out)
    assert c["projects folder"]["ok"] and c["printer config"]["ok"] and c["projects CLAUDE.md"]["ok"]
    dumped = json.dumps(out)
    assert "SECRETSERIAL" not in dumped and "SECRETCODE" not in dumped
    # rerun is idempotent: one block, user text kept
    (root / "CLAUDE.md").write_text("my line\n" + claude)
    run(capsys, "env")
    text = (root / "CLAUDE.md").read_text(encoding="utf-8")
    assert text.startswith("my line\n") and text.count(BEGIN.split(" v")[0]) == 1


def test_env_lists_templates_and_missing_printer_keys(env, capsys):
    (env / "home" / "printer.env").write_text("AD5X_HOST=1.2.3.4\n")
    (env / "home" / "templates" / "PLA").mkdir(parents=True)
    (env / "home" / "templates" / "PLA" / "template.gcode.3mf").write_bytes(b"x")
    _, out = run(capsys, "env", "--check")
    c = checks(out)
    assert not c["printer config"]["ok"] and "AD5X_SERIAL" in c["printer config"]["detail"]
    assert c["slicing templates"]["ok"] and "PLA" in c["slicing templates"]["detail"]


def test_env_enables_plugin_in_projects_folder(env, capsys):
    code, out = run(capsys, "env")
    root = env / "projects"
    assert json.loads((root / ".claude/settings.json").read_text())["enabledPlugins"]["3d-print@3d-print"] is True
    assert checks(out)["plugin enabled here"]["ok"] is True


def test_env_check_reports_plugin_not_enabled(env, capsys):
    (env / "projects").mkdir()
    code, out = run(capsys, "env", "--check")
    assert checks(out)["plugin enabled here"]["ok"] is False


def test_env_projects_refreshes_old_project(env, capsys):
    old = env / "projects/group/old"
    old.mkdir(parents=True)
    (old / "PROJECT.md").write_text("# Old")
    code, out = run(capsys, "env", "--projects")
    assert out["outputs"]["projects"] == [str(old)]
    assert (old / ".claude/settings.json").is_file()
    assert BEGIN in (old / "CLAUDE.md").read_text()


def test_env_projects_skips_a_broken_settings_file(env, capsys):
    root = env / "projects"
    for name in ("a", "b"):
        (root / name).mkdir(parents=True)
        (root / name / "PROJECT.md").write_text("# x")
    (root / "a/.claude").mkdir()
    (root / "a/.claude/settings.json").write_text("{ // not json")
    code, out = run(capsys, "env", "--projects")
    assert out["ok"] is True
    assert out["outputs"]["projects"] == [str(root / "b")]
    assert out["outputs"]["skipped"][0]["path"] == str(root / "a")
    assert (root / "a/.claude/settings.json").read_text() == "{ // not json"


def test_env_reports_solidcraft(env, capsys, tmp_path, monkeypatch):
    _, out = run(capsys, "env", "--check")
    c = checks(out)["SolidCraft"]
    assert not c["ok"] and "solidcraft.io" in c["fix"]
    cli = tmp_path / "solidcraft-cli"
    cli.write_text("")
    monkeypatch.setenv("SOLIDCRAFT_CLI", str(cli))
    _, out = run(capsys, "env", "--check")
    assert checks(out)["SolidCraft"]["ok"] and checks(out)["SolidCraft"]["detail"] == str(cli)


def test_projects_claude_md_lists_print_design(env, capsys):
    run(capsys, "env")
    assert "`print-design`" in (env / "projects" / "CLAUDE.md").read_text()
