"""fill-options: one build per fill, grams and time per option (spec 2026-12-10-fill-options)."""

from pathlib import Path

from print3d import fill

GRAMS = {"strong": 386.0, "balanced": 225.0, "light": 184.0, "hollow": 156.0}  # Winterland, 2026-12-10


def fake_build(grams=GRAMS, warn=None):
    calls = []

    def build_all(parts, filaments, material, project, bed_centre, title, overrides, warnings,
                  scale=(1, 1, 1), slots=None, discard_slicer_changes=False):
        key = Path(project).parent.name
        calls.append({"key": key, "project": Path(project), "overrides": dict(overrides),
                      "discard": discard_slicer_changes})
        if warn and key == warn:
            warnings.append("Setting x=1 did not reach the G-code")
        return {"seconds": 3600, "total_g": grams[key], "package": str(Path(project).with_suffix(".gcode.3mf"))}

    return build_all, calls


def run(monkeypatch, tmp_path, overrides=None, **kw):
    build_all, calls = fake_build(**kw)
    monkeypatch.setattr(fill.pipeline, "build_all", build_all)
    out = fill.fill_options([], [], "PLA", tmp_path / "print" / "land.3mf", (110, 110), "t",
                            overrides or {}, (1, 1, 1), None)
    return out, calls


def test_each_option_builds_in_its_own_folder(monkeypatch, tmp_path):
    out, calls = run(monkeypatch, tmp_path)
    assert [c["key"] for c in calls] == ["strong", "balanced", "light", "hollow"]
    for c in calls:
        assert c["project"] == tmp_path / "print" / "fill" / c["key"] / "land.3mf"
        assert c["overrides"]["infill_combination"] == "0"
    assert calls[0]["overrides"]["sparse_infill_density"] == "30%"
    assert calls[3]["overrides"]["sparse_infill_pattern"] == "lightning"
    by_key = {o["key"]: o for o in out["options"]}
    assert by_key["light"]["total_g"] == 184.0 and by_key["light"]["seconds"] == 3600
    assert by_key["hollow"]["tested_on_printer"] is False and by_key["strong"]["tested_on_printer"] is True


def test_option_overrides_win_over_user_fill_keys(monkeypatch, tmp_path):
    _, calls = run(monkeypatch, tmp_path, {"sparse_infill_density": "50%", "brim_width": "3"})
    assert all(c["overrides"]["brim_width"] == "3" for c in calls)
    assert calls[1]["overrides"]["sparse_infill_density"] == "10%"


def test_big_difference_is_worth_asking(monkeypatch, tmp_path):
    assert run(monkeypatch, tmp_path)[0]["worth_asking"] is True


def test_small_difference_is_not_worth_asking(monkeypatch, tmp_path):
    small = {"strong": 12.0, "balanced": 10.0, "light": 9.5, "hollow": 1.0}  # hollow untested: ignored
    assert run(monkeypatch, tmp_path, grams=small)[0]["worth_asking"] is False


def test_warnings_name_the_option(monkeypatch, tmp_path):
    out, _ = run(monkeypatch, tmp_path, warn="light")
    by_key = {o["key"]: o for o in out["options"]}
    assert by_key["light"]["warnings"] == ["Setting x=1 did not reach the G-code"]
    assert by_key["strong"]["warnings"] == []


def test_fill_options_runs_twice(monkeypatch, tmp_path):
    _, calls = run(monkeypatch, tmp_path)
    assert all(c["discard"] for c in calls)
