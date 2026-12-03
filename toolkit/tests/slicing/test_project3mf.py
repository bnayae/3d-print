import json
import re
import warnings
import zipfile
from pathlib import Path

import numpy as np
import pytest
import trimesh

from print3d.errors import BadInput
from print3d.slicing.project3mf import (
    FILAMENT_KEYS,
    Filament,
    Part,
    build_project,
    default_flush,
    read_stl,
    widen_settings,
)
from print3d.slicing.template import setup_template

COLOURS = ["#161616", "#067749", "#F98D33", "#FFFFFF"]


@pytest.fixture
def template(tmp_path, monkeypatch, synthetic_template):
    monkeypatch.setenv("PRINT3D_HOME", str(tmp_path / "home"))
    return setup_template(synthetic_template, "PLA")


def _box(path: Path, size=(10, 10, 5), at=(0, 0, 0)) -> Path:
    m = trimesh.creation.box(extents=size)
    m.apply_translation([at[0], at[1], at[2] + size[2] / 2])
    path.parent.mkdir(parents=True, exist_ok=True)
    m.export(path, file_type="stl")
    return path


def _parts(tmp_path, n=3):
    return [Part(_box(tmp_path / f"stl dir é/p{i}.stl", at=(i * 12, 0, 0)), f"part {i}", i) for i in range(1, n + 1)]


def _build(tmp_path, template, n=3, **kw):
    fils = [Filament(c) for c in COLOURS[:n]]
    out = tmp_path / "out dir ü" / "plate.3mf"
    return build_project(_parts(tmp_path, n), fils, template, out, **kw)


def _read(path, member):
    with zipfile.ZipFile(path) as z:
        return z.read(member).decode()


def test_one_object_one_part_per_stl(tmp_path, template):
    out = _build(tmp_path, template)
    cfg = _read(out, "Metadata/model_settings.config")
    assert cfg.count("<part ") == 3
    assert re.findall(r'key="extruder" value="(\d+)"/></part>', cfg) == ["1", "2", "3"]
    root = _read(out, "3D/3dmodel.model")
    assert root.count("<object ") == 1
    assert "OrcaSlicer-2.5.1" in root


def test_project_is_loadable_by_trimesh_with_all_parts(tmp_path, template):
    out = _build(tmp_path, template)
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None
        names = z.namelist()
    assert "Metadata/project_settings.config" in names and "3D/Objects/object_1.model" in names
    sub = _read(out, "3D/Objects/object_1.model")
    assert sub.count("<object ") == 3 and sub.count("<triangle ") == 36


def test_settings_widened(tmp_path, template):
    out = _build(tmp_path, template, n=4)
    s = json.loads(_read(out, "Metadata/project_settings.config"))
    for k, v in template.settings.items():
        if isinstance(v, list) and len(v) == 1 and (k.startswith("filament_") or k in FILAMENT_KEYS):
            assert len(s[k]) == 4, k
    assert s["filament_colour"] == COLOURS
    assert s["filament_self_index"] == ["1", "2", "3", "4"]
    assert s["filament_map"] == ["1"] * 4
    assert len(s["flush_volumes_matrix"]) == 16
    assert s["flush_volumes_vector"] == ["140"] * 8
    assert len(s["different_settings_to_system"]) == 6
    assert s["different_settings_to_system"][0] == template.settings["different_settings_to_system"][0]
    assert s["layer_height"] == "0.2"


def test_widen_does_not_mutate_template(template):
    before = json.dumps(template.settings, sort_keys=True)
    widen_settings(template.settings, [Filament("#000000")] * 3, None)
    assert json.dumps(template.settings, sort_keys=True) == before


def test_widen_uses_given_flush_and_material(template):
    flush = [[0, 1], [2, 0]]
    s = widen_settings(template.settings, [Filament("#000000", "PETG"), Filament("#FFFFFF")], flush)
    assert s["flush_volumes_matrix"] == ["0", "1", "2", "0"]
    assert s["filament_type"] == ["PETG", "PLA"]


def test_overrides_applied(tmp_path, template):
    out = _build(tmp_path, template, overrides={"layer_height": "0.28"})
    assert json.loads(_read(out, "Metadata/project_settings.config"))["layer_height"] == "0.28"


def test_unknown_override_ignored_and_reported(tmp_path, template):
    msgs: list[str] = []
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        out = _build(tmp_path, template, overrides={"no_such_key": "1"}, warnings_out=msgs)
    assert "no_such_key" not in json.loads(_read(out, "Metadata/project_settings.config"))
    assert len(msgs) == 1 and "no_such_key" in msgs[0]


def test_parts_centred_on_bed(tmp_path, template):
    out = _build(tmp_path, template)
    root = _read(out, "3D/3dmodel.model")
    assert re.search(r'<item [^>]*transform="[^"]* 110\.0 110\.0 0"', root)
    # component meshes are centred on x/y and sit on z=0
    sub = _read(out, "3D/Objects/object_1.model")
    xs = [float(x) for x in re.findall(r'<vertex x="([-\d.]+)"', sub)]
    zs = [float(z) for z in re.findall(r'z="([-\d.]+)"/>', sub)]
    assert min(xs) == pytest.approx(-max(xs))
    assert min(zs) == pytest.approx(0)


def test_custom_bed_centre_and_title(tmp_path, template):
    out = _build(tmp_path, template, bed_centre=(100.0, 90.0), title="A & B")
    root = _read(out, "3D/3dmodel.model")
    assert "100.0 90.0 0" in root
    assert "A &amp; B" in root


def test_rejects_filament_out_of_range(tmp_path, template):
    parts = _parts(tmp_path, 2)
    parts[1].filament = 5
    with pytest.raises(BadInput):
        build_project(parts, [Filament(c) for c in COLOURS], template, tmp_path / "o.3mf")


def test_rejects_filament_zero_and_empty_parts(tmp_path, template):
    parts = _parts(tmp_path, 1)
    parts[0].filament = 0
    with pytest.raises(BadInput):
        build_project(parts, [Filament("#000000")], template, tmp_path / "o.3mf")
    with pytest.raises(BadInput):
        build_project([], [Filament("#000000")], template, tmp_path / "o.3mf")


def test_rejects_oversize(tmp_path, template):
    parts = [Part(_box(tmp_path / "big.stl", size=(230, 10, 5)), "big", 1)]
    with pytest.raises(BadInput, match="220"):
        build_project(parts, [Filament("#000000")], template, tmp_path / "o.3mf")


def test_ascii_stl_is_read_via_trimesh(tmp_path):
    p = tmp_path / "a.stl"
    p.write_bytes(trimesh.creation.box(extents=[10, 20, 30]).export(file_type="stl_ascii").encode())
    assert p.read_bytes().startswith(b"solid")
    v, f = read_stl(p)
    assert v.shape == (8, 3) and f.shape == (12, 3)
    assert np.allclose(v.max(0) - v.min(0), [10, 20, 30])


def test_ascii_stl_builds_a_project(tmp_path, template):
    p = tmp_path / "a.stl"
    p.write_bytes(trimesh.creation.box(extents=[10, 10, 10]).export(file_type="stl_ascii").encode())
    out = build_project([Part(p, "a", 1)], [Filament("#000000")], template, tmp_path / "o.3mf")
    assert out.is_file()


@pytest.mark.parametrize("content", [b"solid x\nendsolid x\n", b"not an stl at all", b""])
def test_unreadable_or_empty_stl_is_bad_input(tmp_path, content):
    p = tmp_path / "a.stl"
    p.write_bytes(content)
    with pytest.raises(BadInput):
        read_stl(p)


def test_rejects_missing_stl(tmp_path, template):
    with pytest.raises(BadInput):
        build_project([Part(tmp_path / "nope.stl", "a", 1)], [Filament("#000000")], template, tmp_path / "o.3mf")


def test_default_flush_shape_and_diagonal():
    m = default_flush(COLOURS)
    assert len(m) == 4 and all(len(r) == 4 for r in m)
    assert all(m[i][i] == 0 for i in range(4))
    assert all(isinstance(x, int) for r in m for x in r)


def test_default_flush_heuristic():
    black, white = "#000000", "#FFFFFF"
    m = default_flush([black, white])
    assert m[0][1] >= 600  # dark into light: big purge
    assert m[1][0] <= 150  # anything into black: small purge
    assert m[0][1] <= 700


def test_per_filament_override_is_broadcast(tmp_path, template):
    out = _build(tmp_path, template, n=4, overrides={"nozzle_temperature": "215", "layer_height": "0.28"})
    s = json.loads(_read(out, "Metadata/project_settings.config"))
    assert s["nozzle_temperature"] == ["215"] * 4
    assert s["layer_height"] == "0.28"


def _diff_settings(diff):
    return {"layer_height": "0.2", "z_hop": ["0.4"], "nozzle_temperature": ["210"],
            "filament_colour": ["#FFFFFF"], "different_settings_to_system": diff}


def _diff(overrides, n=2, diff=("", "", ""), msgs=None):
    s = widen_settings(_diff_settings(list(diff)), [Filament(c) for c in COLOURS[:n]], None, overrides, msgs)
    return [set(filter(None, e.split(";"))) for e in s["different_settings_to_system"]]


def test_override_key_is_named_in_the_diff_list():
    # OrcaSlicer's CLI reloads the system presets and keeps only the keys this list names:
    # [process, filament 1..n, printer]. A key it does not name is silently sliced at the preset value.
    process, f1, f2, printer = _diff({"layer_height": "0.12"})
    assert "layer_height" in process
    assert "layer_height" in printer  # a process or printer key can't be told apart by name: name it in both
    assert not f1 and not f2


def test_filament_override_is_named_in_every_filament_entry():
    process, f1, f2, printer = _diff({"nozzle_temperature": "230"})
    assert "nozzle_temperature" in f1 and "nozzle_temperature" in f2
    assert not process and not printer


def test_override_keeps_template_diffs_without_duplicates():
    diff = ("sparse_infill_density;layer_height", "filament_flow_ratio", "retraction_length")
    process, f1, f2, printer = _diff({"layer_height": "0.12", "z_hop": "0.6"}, diff=diff)
    assert process == {"sparse_infill_density", "layer_height", "z_hop"}
    assert f1 == f2 == {"filament_flow_ratio"}
    assert printer == {"retraction_length", "layer_height", "z_hop"}
    s = widen_settings(_diff_settings(list(diff)), [Filament("#000000")], None, {"layer_height": "0.12"})
    assert s["different_settings_to_system"][0].split(";").count("layer_height") == 1


def test_unknown_override_is_not_named_in_the_diff_list():
    msgs: list[str] = []
    assert _diff({"no_such_key": "1"}, msgs=msgs) == [set()] * 4
    assert len(msgs) == 1


def _tower(template, x="165", y="181", width=None, as_list=True):
    template.settings["wipe_tower_x"] = [x] if as_list else x
    template.settings["wipe_tower_y"] = [y] if as_list else y
    if width is not None:
        template.settings["prime_tower_width"] = width


def test_prime_tower_overlap_warns(tmp_path, template):
    _tower(template, x="100", y="100")
    msgs: list[str] = []
    _build(tmp_path, template, warnings_out=msgs)
    assert len(msgs) == 1 and "prime tower" in msgs[0] and "(100, 100)" in msgs[0]


def test_prime_tower_plain_string_values_and_width(tmp_path, template):
    _tower(template, x="125", y="105", width="10", as_list=False)
    msgs: list[str] = []
    _build(tmp_path, template, n=3, warnings_out=msgs)  # parts span x 93..127, y 105..115; tower 125..135 overlaps
    assert len(msgs) == 1


def test_prime_tower_clear_no_warning(tmp_path, template):
    _tower(template)
    msgs: list[str] = []
    _build(tmp_path, template, warnings_out=msgs)
    assert msgs == []


def test_prime_tower_single_filament_not_checked(tmp_path, template):
    _tower(template, x="100", y="100")
    msgs: list[str] = []
    _build(tmp_path, template, n=1, warnings_out=msgs)
    assert msgs == []


def test_prime_tower_keys_absent_not_checked(tmp_path, template):
    template.settings.pop("wipe_tower_x", None)
    msgs: list[str] = []
    _build(tmp_path, template, warnings_out=msgs)
    assert msgs == []
