import subprocess
from pathlib import Path

import pytest
import trimesh

from print3d.errors import EnvironmentProblem, Print3dError
from print3d.slicing import orca
from print3d.slicing.orca import SliceResult, find_orca, slice_project
from print3d.slicing.project3mf import Filament, Part, build_project
from print3d.slicing.template import load_template

GCODE = (
    "; HEADER_BLOCK_START\n"
    "; estimated printing time (normal mode) = 1h 2m 3s\n"
    "; filament used [mm] = 1000.00\n"
    "; filament used [g] = 3.00\n"
    "; total filament used [g] = 3.00\n"
    "; HEADER_BLOCK_END\n\nG90\n"
)


class FakeProc:
    def __init__(self, returncode=0, stdout=""):
        self.returncode = returncode
        self.stdout = stdout


class FakeRunner:
    def __init__(self, write_gcode=True, returncode=0, stdout=""):
        self.write_gcode, self.returncode, self.stdout = write_gcode, returncode, stdout
        self.calls = []

    def __call__(self, args, **kw):
        self.calls.append((args, kw))
        if self.write_gcode:
            (Path(args[args.index("--outputdir") + 1]) / "plate_1.gcode").write_text(GCODE, encoding="utf-8")
        return FakeProc(self.returncode, self.stdout)


@pytest.fixture
def fake_orca(monkeypatch, tmp_path):
    exe = tmp_path / "bin" / "orca"
    exe.parent.mkdir()
    exe.write_text("#!/bin/sh\n")
    monkeypatch.setenv("ORCA_SLICER", str(exe))
    return str(exe)


def test_find_orca_env_override(tmp_path):
    exe = tmp_path / "orca"
    exe.write_text("")
    assert find_orca({"ORCA_SLICER": str(exe)}) == exe


def test_find_orca_env_override_missing_file(tmp_path):
    with pytest.raises(EnvironmentProblem) as ei:
        find_orca({"ORCA_SLICER": str(tmp_path / "nope")})
    assert ei.value.exit_code == 3
    assert "ORCA_SLICER" in str(ei.value) and "orcaslicer.com" in ei.value.hint


def test_find_orca_env_override_is_directory(tmp_path):
    with pytest.raises(EnvironmentProblem):
        find_orca({"ORCA_SLICER": str(tmp_path)})


def test_find_orca_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(orca, "MAC_ORCA", tmp_path / "nope")
    monkeypatch.setattr(orca.shutil, "which", lambda name: None)
    with pytest.raises(EnvironmentProblem) as ei:
        find_orca({})
    assert ei.value.exit_code == 3
    assert "orcaslicer.com" in ei.value.hint and "2.5.1" in ei.value.hint


def test_slice_command_line(tmp_path, fake_orca):
    runner = FakeRunner()
    project, outdir = tmp_path / "p.3mf", tmp_path / "out"
    res = slice_project(project, outdir, runner=runner)
    args, kw = runner.calls[0]
    assert args == [
        fake_orca, "--slice", "0", "--outputdir", str(outdir),
        "--export-3mf", str(outdir / "unused.3mf"), str(project),
    ]
    assert kw["encoding"] == "utf-8" and kw["errors"] == "replace" and kw["timeout"] == 900
    assert isinstance(res, SliceResult)
    assert (res.gcode, res.seconds, res.used_g, res.total_g) == (outdir / "plate_1.gcode", 3723, [3.0], 3.0)
    assert res.log == outdir / "slice.log"


def test_export_failure_ignored_when_gcode_exists(tmp_path, fake_orca):
    runner = FakeRunner(returncode=1, stdout="Project export failed\n")
    res = slice_project(tmp_path / "p.3mf", tmp_path / "out", runner=runner)
    assert res.gcode.exists()
    assert "Project export" in res.log.read_text(encoding="utf-8")


def test_no_gcode_raises_with_log_tail(tmp_path, fake_orca):
    lines = [f"line {i}" for i in range(50)]
    runner = FakeRunner(write_gcode=False, returncode=1, stdout="\n".join(lines))
    with pytest.raises(Print3dError) as ei:
        slice_project(tmp_path / "p.3mf", tmp_path / "out", runner=runner)
    assert "line 49" in ei.value.hint and "line 30" in ei.value.hint
    assert "line 29\n" not in ei.value.hint


def test_stale_gcode_is_not_accepted(tmp_path, fake_orca):
    outdir = tmp_path / "out"
    outdir.mkdir()
    (outdir / "plate_1.gcode").write_text(GCODE, encoding="utf-8")
    (outdir / "slice.log").write_text("old log")
    runner = FakeRunner(write_gcode=False, returncode=1, stdout="boom")
    with pytest.raises(Print3dError):
        slice_project(tmp_path / "p.3mf", outdir, runner=runner)
    assert (outdir / "slice.log").read_text() == "boom"


@pytest.mark.parametrize("exc", [FileNotFoundError("x"), PermissionError("x"), OSError("x")])
def test_runner_oserror_becomes_environment_problem(tmp_path, fake_orca, exc):
    def runner(args, **kw):
        raise exc

    with pytest.raises(EnvironmentProblem) as ei:
        slice_project(tmp_path / "p.3mf", tmp_path / "out", runner=runner)
    assert ei.value.exit_code == 3
    assert "ORCA_SLICER" in ei.value.hint


def test_timeout_raises_environment_problem(tmp_path, fake_orca):
    def runner(args, **kw):
        raise subprocess.TimeoutExpired(args, kw["timeout"], output=b"partial")

    with pytest.raises(EnvironmentProblem) as ei:
        slice_project(tmp_path / "p.3mf", tmp_path / "out", timeout=5, runner=runner)
    assert "longer than 5 s" in str(ei.value)
    assert str(tmp_path / "out" / "slice.log") in ei.value.hint
    assert (tmp_path / "out" / "slice.log").read_text() == "partial"


def test_slice_path_with_spaces_and_hebrew(tmp_path, fake_orca):
    project = tmp_path / "Printer 3D" / "מחזיק" / "p.3mf"
    runner = FakeRunner()
    res = slice_project(project, project.parent / "out", runner=runner)
    args, _ = runner.calls[0]
    assert args[-1] == str(project)
    assert res.gcode == project.parent / "out" / "plate_1.gcode" and res.gcode.exists()


@pytest.mark.orca
def test_real_slice_box(tmp_path):
    try:
        find_orca()
        template = load_template("PLA")
    except EnvironmentProblem as e:
        pytest.skip(f"{e} ({e.hint})")
    stl = tmp_path / "box.stl"
    trimesh.creation.box(extents=(20, 20, 20)).export(stl, file_type="stl")
    proj = build_project([Part(stl, "box", 1)], [Filament("#FFFFFF")], template, tmp_path / "box.3mf")
    res = slice_project(proj, tmp_path / "out")
    assert res.gcode.exists() and res.seconds > 0 and res.total_g > 0
