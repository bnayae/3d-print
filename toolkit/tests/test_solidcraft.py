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
        ["/A/solidcraft-cli", "mcp", "--all-tools", "--allow-path", str(projects)]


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
    (tmp_path / "p" / "hat").mkdir(parents=True)
    monkeypatch.chdir(tmp_path / "p" / "hat")  # a project: inside the projects folder, nothing extra
    calls = []
    monkeypatch.setattr(os, "execv", lambda path, argv: calls.append((path, argv)))
    solidcraft.main()
    assert calls == [(str(cli), [str(cli), "mcp", "--all-tools", "--allow-path", str(tmp_path / "p")])]


def test_colour_name():
    assert solidcraft.colour_name("#067749") == "ירוק"
    assert solidcraft.colour_name("#FFFFFF") == "לבן"
    assert solidcraft.colour_name("not-a-colour") == "not-a-colour"


def test_material_name():
    assert solidcraft.material_name(2, "PLA", "#C81E28") == "חריץ 2 · PLA · אדום"
    assert solidcraft.material_name(3, "", "#000000") == "חריץ 3 · ? · שחור"


SLOTS = [{"slot": 1, "colour": "#FFFFFF", "material": "PLA", "has_filament": True},
         {"slot": 2, "colour": "#1E50C8", "material": "PETG", "has_filament": True},
         {"slot": 3, "colour": "#C81E28", "material": "PLA", "has_filament": False},
         {"slot": 4, "colour": "#808080", "material": "Silk", "has_filament": True}]


def test_plan_creates_one_material_per_loaded_slot():
    plan = solidcraft.plan_materials(SLOTS, existing=["Default", "PLA"])
    assert [(m["op"], m["slot"], m["name"]) for m in plan] == [
        ("create", 1, "חריץ 1 · PLA · לבן"), ("create", 2, "חריץ 2 · PETG · כחול"),
        ("create", 4, "חריץ 4 · Silk · אפור")]
    assert [m["density_g_cm3"] for m in plan] == [1.24, 1.27, 1.24]
    assert plan[1]["color"] == "#1E50C8"


def test_a_swapped_spool_edits_the_slots_material_in_place():
    plan = solidcraft.plan_materials(SLOTS[:1], existing=["חריץ 1 · PLA · אדום", "חריץ 2 · PLA · לבן"])
    assert plan == [{"op": "edit", "slot": 1, "material": "חריץ 1 · PLA · אדום", "name": "חריץ 1 · PLA · לבן",
                     "color": "#FFFFFF", "density_g_cm3": 1.24}]


def test_slot_10_is_not_mistaken_for_slot_1():
    plan = solidcraft.plan_materials(SLOTS[:1], existing=["חריץ 10 · PLA · אדום"])
    assert plan[0]["op"] == "create"


def test_mcp_argv_also_allows_a_work_folder_outside_the_projects(tmp_path):
    projects, work = tmp_path / "projects", tmp_path / "elsewhere" / "גינה"
    assert solidcraft.mcp_argv(Path("/A/cli"), projects, work, home=tmp_path / "home") == \
        ["/A/cli", "mcp", "--all-tools", "--allow-path", str(projects), "--allow-path", str(work)]


def test_mcp_argv_skips_a_work_folder_inside_the_projects(tmp_path):
    projects = tmp_path / "projects"
    assert solidcraft.mcp_argv(Path("/A/cli"), projects, projects / "hat", home=tmp_path / "home") == \
        ["/A/cli", "mcp", "--all-tools", "--allow-path", str(projects)]


def test_mcp_argv_never_allows_the_home_folder_or_root(tmp_path):
    projects, home = tmp_path / "projects", tmp_path / "home"
    for work in (home, Path("/")):
        assert solidcraft.mcp_argv(Path("/A/cli"), projects, work, home=home) == \
            ["/A/cli", "mcp", "--all-tools", "--allow-path", str(projects)]


def test_main_allows_the_folder_it_starts_in(monkeypatch, tmp_path):
    cli = tmp_path / "solidcraft-cli"
    cli.write_text("")
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.setenv("SOLIDCRAFT_CLI", str(cli))
    monkeypatch.setenv("PROJECTS_DIR", str(tmp_path / "p"))
    monkeypatch.chdir(work)
    calls = []
    monkeypatch.setattr(os, "execv", lambda path, argv: calls.append(argv))
    solidcraft.main()
    assert calls[0][-2:] == ["--allow-path", str(work)]


def test_a_slot_with_no_colour_gets_a_named_grey():
    plan = solidcraft.plan_materials([{"slot": 1, "colour": "", "material": "PLA", "has_filament": True}], existing=[])
    assert plan[0]["name"] == "חריץ 1 · PLA · ?" and plan[0]["color"] == "#808080"


def test_mcp_argv_lists_every_tool_so_screenshot_and_save_are_callable():
    argv = solidcraft.mcp_argv(Path("/A/cli"), Path("/p"))
    assert argv[:3] == ["/A/cli", "mcp", "--all-tools"]
