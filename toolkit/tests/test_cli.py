import functools
import json
import zipfile
from pathlib import Path

import pytest
import trimesh

from print3d import cli
from print3d.slicing import orca
from print3d.slicing.template import setup_template
from fixtures_gen import make_synthetic_template
from slicing.test_orca import GCODE, FakeRunner, fake_orca  # noqa: F401

KEYS = {"ok", "command", "outputs", "warnings", "method", "assumptions"}


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("PRINT3D_HOME", str(tmp_path / "home"))
    return tmp_path / "home"


@pytest.fixture
def template(home, tmp_path):
    setup_template(make_synthetic_template(tmp_path / "gui" / "pkg.gcode.3mf"), "PLA")


@pytest.fixture
def stl(tmp_path):
    d = tmp_path / "מודל: חלק"
    d.mkdir()
    p = d / "box.stl"
    trimesh.creation.box(extents=[20, 20, 20]).export(p)
    return p


def run(capsys, *argv):
    code = cli.main([str(a) for a in argv])
    out = capsys.readouterr()
    return code, json.loads(out.out), out.err


def test_cli_envelope_shape(capsys, stl):
    code, env, err = run(capsys, "inspect", stl)
    assert code == 0 and err == ""
    assert set(env) == KEYS
    assert env["ok"] is True and env["command"] == "inspect"
    assert env["method"] == "trimesh mesh analysis"
    assert env["outputs"]["fits_bed"] is True


def test_cli_bad_input_exit_2(capsys, tmp_path):
    code, env, _ = run(capsys, "inspect", tmp_path / "nope.stl")
    assert code == 2 and env["ok"] is False and env["outputs"] == {}
    assert env["error"] and "hint" in env


def test_cli_argparse_error_is_json(capsys):
    code, env, err = run(capsys, "project", "--bogus")
    assert code == 2 and env["ok"] is False and "usage" not in err
    code, env, _ = run(capsys)
    assert code == 2 and env["ok"] is False


def test_cli_missing_template_exit_3(capsys, home, stl, tmp_path):
    code, env, _ = run(capsys, "project", "--part", f"{stl}:box:1", "--colour", "#FF0000", "-o", tmp_path / "p.3mf")
    assert code == 3 and env["ok"] is False and "3dp setup" in env["hint"]


def test_bad_part_spec(capsys, template, tmp_path):
    code, env, _ = run(capsys, "project", "--part", "nocolons", "--colour", "#FF0000", "-o", tmp_path / "p.3mf")
    assert code == 2 and "--part" in env["error"]
    code, env, _ = run(capsys, "project", "--part", "a.stl:n:x", "--colour", "#FF0000", "-o", tmp_path / "p.3mf")
    assert code == 2
    code, env, _ = run(capsys, "project", "--part", "a.stl:n:1", "--colour", "#FF0000", "--set", "nokv",
                       "-o", tmp_path / "p.3mf")
    assert code == 2


def test_setup_and_init(capsys, home, tmp_path):
    pkg = make_synthetic_template(tmp_path / "gui" / "pkg.gcode.3mf")
    code, env, _ = run(capsys, "setup", "--from", pkg, "--material", "pla")
    assert code == 0 and env["outputs"]["material"] == "PLA"
    code, env, _ = run(capsys, "init", tmp_path / "proj", "--title", "Vase")
    assert code == 0 and (tmp_path / "proj" / "PROJECT.md").is_file()


def test_project_stores_metadata_and_package_reads_it(capsys, template, stl, tmp_path, monkeypatch):
    proj = tmp_path / "out dir" / "p.3mf"
    code, env, _ = run(capsys, "project", "--part", f"{stl}:Box:1", "--colour", "#FF0000",
                       "--bed-centre", "100,90", "--set", "layer_height=0.12", "-o", proj)
    assert code == 0 and env["outputs"]["project"] == str(proj)
    meta = json.loads(zipfile.ZipFile(proj).read("Metadata/print3d.json"))
    assert meta["parts"] == [{"stl": str(stl.resolve()), "name": "Box", "filament": 1}]
    assert meta["filaments"] == [{"colour": "#FF0000", "material": "PLA"}]
    assert meta["bed_centre"] == [100.0, 90.0] and meta["material"] == "PLA"

    gcode = tmp_path / "plate_1.gcode"
    gcode.write_text(GCODE, encoding="utf-8")
    out = tmp_path / "res.gcode.3mf"
    code, env, _ = run(capsys, "package", gcode, "--project", proj, "-o", out)
    assert code == 0, env.get("error")
    assert zipfile.is_zipfile(out)
    assert "Metadata/plate_1.gcode" in zipfile.ZipFile(out).namelist()


def test_package_rejects_foreign_project(capsys, template, tmp_path):
    foreign = tmp_path / "f.3mf"
    with zipfile.ZipFile(foreign, "w") as z:
        z.writestr("x", "y")
    g = tmp_path / "g.gcode"
    g.write_text("")
    code, env, _ = run(capsys, "package", g, "--project", foreign, "-o", tmp_path / "o.gcode.3mf")
    assert code == 2 and "print3d.json" in env["error"]


def test_build_writes_build_json(capsys, template, stl, tmp_path, monkeypatch, fake_orca):
    monkeypatch.setattr(orca, "slice_project", functools.partial(orca.slice_project, runner=FakeRunner()))
    out = tmp_path / "print" / "model.3mf"
    code, env, _ = run(capsys, "build", "--part", f"{stl}:Box:1", "--colour", "#FF0000", "-o", out)
    assert code == 0, env.get("error")
    bj = json.loads((tmp_path / "print" / "build.json").read_text())
    assert bj["seconds"] == 3723 and bj["total_g"] == 3.0 and bj["used_g"] == [3.0]
    assert bj["tool_count"] == 1 and bj["mapping"] == [{"tool": 0, "slot": 1}]
    assert (tmp_path / "print" / "model.gcode.3mf").is_file()
    assert bj["package"] == str(tmp_path / "print" / "model.gcode.3mf") and bj["project"] == str(out)
    assert (tmp_path / "print" / "slice" / "plate_1.gcode").is_file()
    assert env["outputs"]["package"] == bj["package"]


def test_slice_default_outdir(capsys, template, stl, tmp_path, monkeypatch, fake_orca):
    monkeypatch.setattr(orca, "slice_project", functools.partial(orca.slice_project, runner=FakeRunner()))
    proj = tmp_path / "pp" / "p.3mf"
    run(capsys, "project", "--part", f"{stl}:Box:1", "--colour", "#FF0000", "-o", proj)
    code, env, _ = run(capsys, "slice", proj)
    assert code == 0 and (tmp_path / "pp" / "slice" / "plate_1.gcode").is_file()
    assert env["outputs"]["seconds"] == 3723


def test_warnings_reach_envelope(capsys, template, home, stl, tmp_path):
    pkg = home / "templates" / "PLA" / "template.gcode.3mf"
    with zipfile.ZipFile(pkg) as z:
        files = {n: z.read(n) for n in z.namelist()}
    settings = json.loads(files["Metadata/project_settings.config"])
    settings.update(wipe_tower_x="200", wipe_tower_y="100", prime_tower_width="35")
    files["Metadata/project_settings.config"] = json.dumps(settings).encode()
    with zipfile.ZipFile(pkg, "w") as z:
        for n, b in files.items():
            z.writestr(n, b)
    args = ("project", "--part", f"{stl}:Box:1", "--colour", "#FF0000", "--colour", "#00FF00", "-o", tmp_path / "p.3mf")
    code, env, _ = run(capsys, *args, "--bed-centre", "215,110")
    assert code == 0 and any("--bed-centre" in w for w in env["warnings"])
    code, env, _ = run(capsys, *args, "--bed-centre", "60,110")
    assert code == 0 and env["warnings"] == []


def test_failed_build_removes_stale_outputs(capsys, template, stl, tmp_path, monkeypatch, fake_orca):
    monkeypatch.setattr(orca, "slice_project",
                        functools.partial(orca.slice_project, runner=FakeRunner(write_gcode=False, returncode=1)))
    d = tmp_path / "print"
    d.mkdir()
    (d / "build.json").write_text("{}")
    (d / "model.gcode.3mf").write_bytes(b"stale")
    code, env, _ = run(capsys, "build", "--part", f"{stl}:Box:1", "--colour", "#FF0000", "-o", d / "model.3mf")
    assert code != 0 and env["ok"] is False
    assert not (d / "build.json").exists() and not (d / "model.gcode.3mf").exists()


def test_unexpected_error_is_json_envelope_exit_3(capsys, monkeypatch, stl):
    def boom(path):
        raise ZeroDivisionError("oops")

    monkeypatch.setattr(cli, "inspect_file", boom)
    monkeypatch.delenv("PRINT3D_DEBUG", raising=False)
    code, env, err = run(capsys, "inspect", stl)
    assert code == 3 and env["ok"] is False and set(env) == KEYS | {"error", "hint"}
    assert env["error"] == "unexpected error: ZeroDivisionError: oops"
    assert "report" in env["hint"] and "bug" in env["hint"]
    assert "Traceback" not in err


def test_unexpected_error_traceback_only_with_debug(capsys, monkeypatch, stl):
    def boom(path):
        raise ZeroDivisionError("oops")

    monkeypatch.setattr(cli, "inspect_file", boom)
    monkeypatch.setenv("PRINT3D_DEBUG", "1")
    code, env, err = run(capsys, "inspect", stl)
    assert code == 3 and "Traceback" in err and "ZeroDivisionError" in err


def test_init_relative_dir_goes_under_projects_dir(capsys, home, tmp_path, monkeypatch):
    monkeypatch.setenv("PROJECTS_DIR", str(tmp_path / "projects"))
    code, env, _ = run(capsys, "init", "greek-mythology/medusa-coin", "--title", "Medusa coin")
    target = tmp_path / "projects" / "greek-mythology" / "medusa-coin"
    assert code == 0 and env["outputs"]["dir"] == str(target)
    assert (target / "PROJECT.md").is_file()


def test_init_absolute_dir_is_used_as_is(capsys, home, tmp_path, monkeypatch):
    monkeypatch.setenv("PROJECTS_DIR", str(tmp_path / "projects"))
    code, env, _ = run(capsys, "init", tmp_path / "elsewhere")
    assert code == 0 and env["outputs"]["dir"] == str(tmp_path / "elsewhere")


def _object_extent(proj):
    import re as _re
    xml = zipfile.ZipFile(proj).read("3D/Objects/object_1.model").decode()
    xs = [float(v) for v in _re.findall(r'x="([-0-9.]+)"', xml)]
    zs = [float(v) for v in _re.findall(r'z="([-0-9.]+)"', xml)]
    return max(xs) - min(xs), min(zs), max(zs)


@pytest.mark.parametrize("scale", ["0.5", "50%"])
def test_project_scale_shrinks_mesh_and_is_recorded(capsys, template, stl, tmp_path, scale):
    proj = tmp_path / "p.3mf"
    code, env, _ = run(capsys, "project", "--part", f"{stl}:Box:1", "--colour", "#FF0000",
                       "--scale", scale, "-o", proj)
    assert code == 0, env.get("error")
    width, zmin, zmax = _object_extent(proj)
    assert width == pytest.approx(10.0) and zmin == pytest.approx(0) and zmax == pytest.approx(10.0)
    assert json.loads(zipfile.ZipFile(proj).read("Metadata/print3d.json"))["scale"] == 0.5


@pytest.mark.parametrize("scale", ["0", "-1", "abc", "20"])
def test_project_scale_rejects_bad_or_oversize(capsys, template, stl, tmp_path, scale):
    code, env, _ = run(capsys, "project", "--part", f"{stl}:Box:1", "--colour", "#FF0000",
                       "--scale", scale, "-o", tmp_path / "p.3mf")
    assert code == 2 and env["hint"]


def test_project_scale_per_axis(capsys, template, stl, tmp_path):
    proj = tmp_path / "p.3mf"
    code, env, _ = run(capsys, "project", "--part", f"{stl}:Box:1", "--colour", "#FF0000",
                       "--scale", "2,2,0.5", "-o", proj)
    assert code == 0, env.get("error")
    width, zmin, zmax = _object_extent(proj)
    assert width == pytest.approx(40.0) and zmax - zmin == pytest.approx(10.0)
    assert json.loads(zipfile.ZipFile(proj).read("Metadata/print3d.json"))["scale"] == [2.0, 2.0, 0.5]


def test_project_fit_bed_picks_largest_uniform_scale(capsys, template, stl, tmp_path):
    proj = tmp_path / "p.3mf"
    code, env, _ = run(capsys, "project", "--part", f"{stl}:Box:1", "--colour", "#FF0000",
                       "--fit", "bed", "-o", proj)
    assert code == 0, env.get("error")
    width, zmin, zmax = _object_extent(proj)
    assert width == pytest.approx(210.0)  # 220 mm bed minus a 5 mm margin each side
    assert json.loads(zipfile.ZipFile(proj).read("Metadata/print3d.json"))["scale"] == pytest.approx(10.5)


def test_project_scale_and_fit_together_is_refused(capsys, template, stl, tmp_path):
    code, env, _ = run(capsys, "project", "--part", f"{stl}:Box:1", "--colour", "#FF0000",
                       "--scale", "2", "--fit", "bed", "-o", tmp_path / "p.3mf")
    assert code == 2


def test_init_under_projects_dir_ignores_private_area(capsys, home, tmp_path, monkeypatch):
    monkeypatch.setenv("PROJECTS_DIR", str(tmp_path / "projects"))
    code, env, _ = run(capsys, "init", "a/b")
    assert code == 0
    assert "_private/" in (tmp_path / "projects" / ".gitignore").read_text().splitlines()


def test_build_records_colours_and_slots(capsys, template, stl, tmp_path, monkeypatch, fake_orca):
    monkeypatch.setattr(orca, "slice_project", functools.partial(orca.slice_project, runner=FakeRunner()))
    out = tmp_path / "print" / "model.3mf"
    code, env, _ = run(capsys, "build", "--part", f"{stl}:Box:1", "--colour", "#ff0000",
                       "--slots", "3", "-o", out)
    assert code == 0, env.get("error")
    bj = json.loads((tmp_path / "print" / "build.json").read_text())
    assert bj["colours"] == ["#FF0000"] and bj["mapping"] == [{"tool": 0, "slot": 3}]


def test_build_slots_count_must_match(capsys, template, stl, tmp_path):
    code, env, _ = run(capsys, "build", "--part", f"{stl}:Box:1", "--colour", "#FF0000",
                       "--slots", "1,2", "-o", tmp_path / "m.3mf")
    assert code == 2 and "slot" in env["error"].lower()


def test_status_command(capsys, monkeypatch):
    from print3d import status
    monkeypatch.setattr(status, "read_status", lambda cfg, http=None: {"reachable": False, "state": "unknown"})
    code, env, _ = run(capsys, "status")
    assert code == 0 and env["outputs"]["state"] == "unknown"


# ---------- changes made in OrcaSlicer ----------

def _orca_save(project):
    """Rewrite the project the way OrcaSlicer saves it: our metadata file is gone."""
    import shutil
    tmp = project.with_suffix(".tmp")
    with zipfile.ZipFile(project) as src, zipfile.ZipFile(tmp, "w") as dst:
        for item in src.infolist():
            if item.filename != "Metadata/print3d.json":
                dst.writestr(item, src.read(item.filename))
    shutil.move(tmp, project)


def _build(capsys, stl, out, *extra):
    return run(capsys, "build", "--part", f"{stl}:Box:1", "--colour", "#FF0000", "--slots", "3", *extra, "-o", out)


def test_meta_survives_an_orca_save(capsys, template, stl, tmp_path, monkeypatch, fake_orca):
    from print3d import pipeline
    monkeypatch.setattr(orca, "slice_project", functools.partial(orca.slice_project, runner=FakeRunner()))
    out = tmp_path / "print" / "model.3mf"
    assert _build(capsys, stl, out)[0] == 0
    _orca_save(out)
    assert pipeline.read_meta(out)["filaments"][0]["colour"].upper() == "#FF0000"


def test_reslice_uses_the_saved_project(capsys, template, stl, tmp_path, monkeypatch, fake_orca):
    monkeypatch.setattr(orca, "slice_project", functools.partial(orca.slice_project, runner=FakeRunner()))
    out = tmp_path / "print" / "model.3mf"
    assert _build(capsys, stl, out)[0] == 0
    _orca_save(out)
    (tmp_path / "print" / "model.gcode.3mf").unlink()
    code, env, _ = run(capsys, "reslice", out)
    assert code == 0, env.get("error")
    bj = json.loads((tmp_path / "print" / "build.json").read_text())
    assert bj["seconds"] == 3723 and bj["mapping"] == [{"tool": 0, "slot": 3}] and bj["colours"] == ["#FF0000"]
    assert (tmp_path / "print" / "model.gcode.3mf").is_file() and env["outputs"]["package"] == bj["package"]


def test_build_keeps_changes_made_in_orca(capsys, template, stl, tmp_path, monkeypatch, fake_orca):
    import os
    monkeypatch.setattr(orca, "slice_project", functools.partial(orca.slice_project, runner=FakeRunner()))
    out = tmp_path / "print" / "model.3mf"
    assert _build(capsys, stl, out)[0] == 0
    later = (tmp_path / "print" / "build.json").stat().st_mtime + 60
    os.utime(out, (later, later))
    code, env, _ = _build(capsys, stl, out)
    assert code == 2 and "OrcaSlicer" in env["error"] and "reslice" in env["hint"]
    code, env, _ = _build(capsys, stl, out, "--discard-slicer-changes")
    assert code == 0, env.get("error")


SLOTS_1 = [{"slot": 1, "colour": "#ffffff", "material": "PLA", "has_filament": True}]


def _cli(capsys, *argv):
    code = cli.main([str(a) for a in argv])
    return code, json.loads(capsys.readouterr().out)


def test_solidcraft_materials_reads_the_printer(monkeypatch, capsys):
    monkeypatch.setattr(cli, "load_printer_config", lambda: None)
    monkeypatch.setattr(cli.status, "read_status", lambda cfg: {"reachable": True, "slots": SLOTS_1})
    code, out = _cli(capsys, "solidcraft-materials", "--existing", "חריץ 1 · PLA · אדום")
    assert code == 0
    assert out["outputs"]["materials"] == [{"op": "edit", "slot": 1, "material": "חריץ 1 · PLA · אדום",
                                            "name": "חריץ 1 · PLA · לבן", "color": "#FFFFFF",
                                            "density_g_cm3": 1.24}]


def test_solidcraft_materials_with_the_printer_off(monkeypatch, capsys):
    monkeypatch.setattr(cli, "load_printer_config", lambda: None)
    monkeypatch.setattr(cli.status, "read_status", lambda cfg: {"reachable": False, "state": "unreachable"})
    code, out = _cli(capsys, "solidcraft-materials")
    assert code == 3 and not out["ok"] and out["hint"]


def test_solidcraft_materials_says_why_the_printer_cant_be_read(monkeypatch, capsys):
    monkeypatch.setattr(cli, "load_printer_config", lambda: None)
    monkeypatch.setattr(cli.status, "read_status",
                        lambda cfg: {"reachable": False, "state": "unknown", "reason": "AD5X_SERIAL is not set"})
    code, out = _cli(capsys, "solidcraft-materials")
    assert code == 3 and "AD5X_SERIAL is not set" in out["error"]


class AdaptiveRunner(FakeRunner):
    """Slices like the 2026-12-07 landscape plate that hung the printer."""

    def __call__(self, args, **kw):
        proc = super().__call__(args, **kw)
        g = Path(args[args.index("--outputdir") + 1]) / "plate_1.gcode"
        g.write_text(g.read_text(encoding="utf-8") + "; sparse_infill_pattern = adaptivecubic\n", encoding="utf-8")
        return proc


def test_build_warns_about_infill_that_hangs_the_printer(capsys, template, stl, tmp_path, monkeypatch, fake_orca):
    monkeypatch.setattr(orca, "slice_project", functools.partial(orca.slice_project, runner=AdaptiveRunner()))
    code, env, _ = _build(capsys, stl, tmp_path / "print" / "model.3mf")
    assert code == 0 and any("adaptivecubic" in w for w in env["warnings"])


def test_reslice_warns_about_infill_that_hangs_the_printer(capsys, template, stl, tmp_path, monkeypatch, fake_orca):
    monkeypatch.setattr(orca, "slice_project", functools.partial(orca.slice_project, runner=FakeRunner()))
    out = tmp_path / "print" / "model.3mf"
    assert _build(capsys, stl, out)[0] == 0
    monkeypatch.setattr(orca, "slice_project", functools.partial(orca.slice_project, runner=AdaptiveRunner()))
    code, env, _ = run(capsys, "reslice", out)
    assert code == 0 and any("adaptivecubic" in w for w in env["warnings"])


def test_cli_fill_options_envelope(capsys, template, stl, tmp_path, monkeypatch, fake_orca):
    monkeypatch.setattr(orca, "slice_project", functools.partial(orca.slice_project, runner=FakeRunner()))
    out = tmp_path / "print" / "model.3mf"
    code, env, _ = run(capsys, "fill-options", "--part", f"{stl}:Box:1", "--colour", "#FF0000", "--slots", "3", "-o", out)
    assert code == 0, env.get("error")
    keys = [o["key"] for o in env["outputs"]["options"]]
    assert keys == ["strong", "balanced", "light", "hollow"]
    assert (tmp_path / "print" / "fill" / "light" / "model.gcode.3mf").is_file()
    assert "worth_asking" in env["outputs"]
