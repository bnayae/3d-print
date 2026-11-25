import json
import zipfile

import pytest

from fixtures_gen import MEMBERS
from print3d.errors import BadInput, EnvironmentProblem
from print3d.slicing.template import load_template, setup_template


@pytest.fixture
def home(tmp_path, monkeypatch):
    h = tmp_path / "home"
    monkeypatch.setenv("PRINT3D_HOME", str(h))
    return h


def test_setup_copies_into_home(home, synthetic_template):
    t = setup_template(synthetic_template, "PLA")
    assert t.package_path == home / "templates" / "PLA" / "template.gcode.3mf"
    assert t.package_path.is_file()
    assert (home / "templates" / "PLA" / "project_settings.json").is_file()
    assert t.file_order[0] == "[Content_Types].xml"
    assert t.file_order == MEMBERS
    assert t.orca_version == "2.5.1"
    assert t.settings["layer_height"] == "0.2"
    on_disk = json.loads((home / "templates" / "PLA" / "project_settings.json").read_text())
    assert on_disk == t.settings


def test_setup_rejects_non_package(home, tmp_path):
    bad = tmp_path / "plain.zip"
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("hello.txt", "x")
    with pytest.raises(BadInput) as e:
        setup_template(bad, "PLA")
    assert "Export plate sliced file" in e.value.hint


def test_setup_rejects_non_zip(home, tmp_path):
    bad = tmp_path / "x.3mf"
    bad.write_text("nope")
    with pytest.raises(BadInput):
        setup_template(bad, "PLA")


def test_load_roundtrip(home, synthetic_template):
    setup_template(synthetic_template, "PETG")
    t = load_template("petg")
    assert t.material == "PETG"
    assert t.orca_version == "2.5.1"
    assert t.settings["filament_type"] == ["PLA"]


def test_load_missing_template_hint(home):
    with pytest.raises(EnvironmentProblem) as e:
        load_template("PLA")
    assert "3dp setup --from" in e.value.hint


def test_material_uppercased(home, synthetic_template):
    t = setup_template(synthetic_template, "pla")
    assert t.material == "PLA"
    assert t.package_path.parent.name == "PLA"


@pytest.mark.parametrize("bad", ["../x", "PLA/../../..", "", "a/b", "..", "PLA\n", "PLA\r\n", " PLA"])
def test_material_rejects_path_tricks(home, synthetic_template, bad):
    with pytest.raises(BadInput) as e:
        setup_template(synthetic_template, bad)
    assert "PLA-CF" in e.value.hint
    with pytest.raises(BadInput):
        load_template(bad)
    assert not (home / "X").exists() and not (home / "templates").exists()


def test_material_with_dash_ok(home, synthetic_template):
    assert setup_template(synthetic_template, "pla-cf").material == "PLA-CF"


def test_template_without_plate_json_is_rejected(home, tmp_path, synthetic_template):
    bad = tmp_path / "noplate.gcode.3mf"
    with zipfile.ZipFile(synthetic_template) as src, zipfile.ZipFile(bad, "w") as dst:
        for i in src.infolist():
            if i.filename != "Metadata/plate_1.json":
                dst.writestr(i, src.read(i.filename))
    with pytest.raises(BadInput, match="plate_1.json"):
        setup_template(bad, "PLA")
