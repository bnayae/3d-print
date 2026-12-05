import os
import subprocess
from pathlib import Path

import pytest

from print3d import solidcraft
from print3d.errors import EnvironmentProblem


def test_find_cli_prefers_the_env_override(tmp_path):
    cli = tmp_path / "solidcraft-cli"
    cli.write_text("")
    assert solidcraft.find_cli({"SOLIDCRAFT_CLI": str(cli)}) == cli


def test_find_cli_override_to_a_missing_file_fails_with_the_hint(tmp_path):
    with pytest.raises(EnvironmentProblem) as e:
        solidcraft.find_cli({"SOLIDCRAFT_CLI": str(tmp_path / "nope")})
    assert "solidcraft.io" in e.value.hint


def test_find_cli_falls_back_to_spotlight(tmp_path, monkeypatch):
    monkeypatch.setattr(solidcraft, "MAC_CLI", tmp_path / "missing")
    app = tmp_path / "Apps" / "SolidCraft.app"
    (app / "Contents/MacOS").mkdir(parents=True)
    (app / "Contents/MacOS/solidcraft-cli").write_text("")
    seen = []

    def run(argv, **kw):
        seen.append(argv)
        return subprocess.CompletedProcess(argv, 0, stdout=f"{app}\n", stderr="")

    assert solidcraft.find_cli({}, run=run) == app / "Contents/MacOS/solidcraft-cli"
    assert seen[0][0] == "mdfind" and solidcraft.BUNDLE_ID in seen[0][1]


def test_find_cli_not_installed(tmp_path, monkeypatch):
    monkeypatch.setattr(solidcraft, "MAC_CLI", tmp_path / "missing")

    def run(argv, **kw):
        return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

    with pytest.raises(EnvironmentProblem):
        solidcraft.find_cli({}, run=run)


def test_mcp_argv_allows_the_projects_folder_as_one_argument():
    projects = Path("/Users/x/Documents/3d print/פרויקטים")
    assert solidcraft.mcp_argv(Path("/A/solidcraft-cli"), projects) == \
        ["/A/solidcraft-cli", "mcp", "--allow-path", str(projects)]


def test_main_without_solidcraft_exits_1_with_the_hint_on_stderr(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("SOLIDCRAFT_CLI", str(tmp_path / "nope"))
    with pytest.raises(SystemExit) as e:
        solidcraft.main()
    out = capsys.readouterr()
    assert e.value.code == 1 and out.out == "" and "solidcraft.io" in out.err


def test_main_execs_the_server(monkeypatch, tmp_path):
    cli = tmp_path / "solidcraft-cli"
    cli.write_text("")
    monkeypatch.setenv("SOLIDCRAFT_CLI", str(cli))
    monkeypatch.setenv("PROJECTS_DIR", str(tmp_path / "p"))
    calls = []
    monkeypatch.setattr(os, "execv", lambda path, argv: calls.append((path, argv)))
    solidcraft.main()
    assert calls == [(str(cli), [str(cli), "mcp", "--allow-path", str(tmp_path / "p")])]
