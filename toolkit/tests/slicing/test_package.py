import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

import pytest
import trimesh
from PIL import Image

from print3d.errors import BadInput
from print3d.slicing.package import add_thumbnail_block, package_gcode, parse_header, slice_info_xml
from print3d.slicing.project3mf import Filament, Part
from print3d.slicing.template import setup_template
from print3d.slicing.thumbnail import render_top

GCODE = (
    "; HEADER_BLOCK_START\n"
    "; estimated printing time (normal mode) = 0d 1h 2m 3s\n"
    "; filament used [mm] = 1000,2000\n"
    "; filament used [g] = 1.5,2.5\n"
    "; total filament used [g] = 4.0\n"
    "; HEADER_BLOCK_END\n\n"
    "G90\nG1 X1 Y1\n"
)
FILS = [Filament("#FF0000"), Filament("#00FF00")]


@pytest.fixture
def template(tmp_path, monkeypatch, synthetic_template):
    monkeypatch.setenv("PRINT3D_HOME", str(tmp_path / "home"))
    return setup_template(synthetic_template, "PLA")


def _box(path: Path, at):
    m = trimesh.creation.box(extents=(10, 10, 5))
    m.apply_translation([at, 0, 2.5])
    path.parent.mkdir(parents=True, exist_ok=True)
    m.export(path, file_type="stl")
    return path


@pytest.fixture
def parts(tmp_path):
    return [Part(_box(tmp_path / "stl é" / f"p{i}.stl", i * 12), f"p{i}", i) for i in (1, 2)]


@pytest.fixture
def packaged(tmp_path, template, parts):
    g = tmp_path / "g dir ü" / "plate_1.gcode"
    g.parent.mkdir()
    g.write_text(GCODE)
    return package_gcode(g, parts, FILS, template, tmp_path / "o ü" / "x.gcode.3mf", "my obj", (100.0, 100.0))


def _z(path):
    return zipfile.ZipFile(path)


def test_parse_header():
    h = parse_header(GCODE)
    assert (h.seconds, h.used_m, h.used_g, h.total_g) == (3723, [1.0, 2.0], [1.5, 2.5], 4.0)


@pytest.mark.parametrize("t,secs", [("2m 3s", 123), ("1h 2m 3s", 3723), ("1d 0h 0m 1s", 86401), ("45s", 45)])
def test_time_formats(t, secs):
    assert parse_header(GCODE.replace("0d 1h 2m 3s", t)).seconds == secs


def test_missing_header_is_bad_input():
    with pytest.raises(BadInput, match="no Orca header block"):
        parse_header("G90\n")


def test_thumbnail_block_once():
    png = render_top([], [], 140, 110)
    once = add_thumbnail_block(GCODE, png)
    twice = add_thumbnail_block(once, png)
    assert twice == once
    assert twice.count("THUMBNAIL_BLOCK_START") == 1
    assert "thumbnail begin 140x110" in twice
    assert twice.index("; HEADER_BLOCK_END\n\n; THUMBNAIL_BLOCK_START") >= 0


def test_render_top_empty_is_transparent():
    img = Image.open(io.BytesIO(render_top([], [], 64, 32)))
    assert img.size == (64, 32) and img.getextrema()[3] == (0, 0)


def test_render_top_draws_colours(parts):
    img = Image.open(io.BytesIO(render_top(parts, ["#FF0000", "#00FF00"], 128))).convert("RGBA")
    px = {c[1][:3] for c in img.getcolors(maxcolors=100000) if c[1][3]}
    assert (255, 0, 0) in px and (0, 255, 0) in px


def test_package_keeps_template_file_order(packaged, template):
    assert _z(packaged).namelist() == template.file_order


def test_md5_uppercase_matches_gcode(packaged):
    z = _z(packaged)
    md5 = z.read("Metadata/plate_1.gcode.md5").decode()
    assert md5 == hashlib.md5(z.read("Metadata/plate_1.gcode")).hexdigest().upper()
    assert b"THUMBNAIL_BLOCK_START" in z.read("Metadata/plate_1.gcode")


def test_slice_info_one_element_per_line(packaged):
    lines = _z(packaged).read("Metadata/slice_info.config").decode().splitlines()
    fil = [l for l in lines if l.lstrip().startswith("<filament ")]
    assert len(fil) == 2 and all(l.rstrip().endswith("/>") for l in fil)
    assert 'key="prediction" value="3723"' in "\n".join(lines)
    assert 'key="OrcaSlicer-Version" value="2.5.1"' in "\n".join(lines)
    assert 'filament_list="0 1"' in "\n".join(lines)
    assert 'used_m="1.00" used_g="1.50"' in fil[0] and 'color="#00FF00"' in fil[1]
    assert 'name="my obj"' in "\n".join(lines)


def test_slice_info_too_few_filaments():
    with pytest.raises(BadInput):
        slice_info_xml(parse_header(GCODE), FILS * 2, "o", "2.5.1")


def test_plate_json_colours(packaged):
    z = _z(packaged)
    pj = json.loads(z.read("Metadata/plate_1.json"))
    assert pj["filament_colors"] == ["#FF0000", "#00FF00"] and pj["filament_ids"] == [0, 1]
    assert pj["bbox_all"] == [100 - 11, 95, 100 + 11, 105]
    assert pj["bbox_objects"][0]["name"] == "my obj" and pj["bbox_objects"][0]["id"] == 100
    seq = json.loads(z.read("Metadata/filament_sequence.json"))
    assert seq == {"plate_1": {"nozzle_sequence": [0], "optimal_assignment": [0], "sequence": [1, 2]}}


def test_pngs_sizes(packaged):
    z = _z(packaged)
    for n, s in [("plate_1", 512), ("plate_no_light_1", 512), ("top_1", 512), ("pick_1", 512), ("plate_1_small", 128)]:
        assert Image.open(io.BytesIO(z.read(f"Metadata/{n}.png"))).size == (s, s)


REPLACED = {
    "Metadata/plate_1.gcode", "Metadata/plate_1.gcode.md5", "Metadata/slice_info.config",
    "Metadata/plate_1.json", "Metadata/filament_sequence.json", "Metadata/plate_1.png",
    "Metadata/plate_no_light_1.png", "Metadata/top_1.png", "Metadata/pick_1.png", "Metadata/plate_1_small.png",
}


def test_package_does_not_touch_template_settings(packaged, template):
    with _z(template.package_path) as t, _z(packaged) as o:
        assert o.read("Metadata/project_settings.config") == t.read("Metadata/project_settings.config")
        for n in t.namelist():
            if n not in REPLACED:
                assert o.read(n) == t.read(n), n


@pytest.mark.parametrize("header_end", [
    "; HEADER_BLOCK_END\r\n\r\n",
    "; HEADER_BLOCK_END\n",
    "; HEADER_BLOCK_END  \n\n\n",
    "; HEADER_BLOCK_END\r\n",
])
def test_thumbnail_block_tolerates_header_end_variants(header_end):
    png = render_top([], [], 140, 110)
    gcode = GCODE.replace("; HEADER_BLOCK_END\n\n", header_end)
    if "\r" in header_end:  # a whole CRLF file, not just one line
        gcode = gcode.replace("\r\n", "\n").replace("\n", "\r\n")
    out = add_thumbnail_block(gcode, png)
    assert out.count("; THUMBNAIL_BLOCK_START") == 1
    assert out.index("HEADER_BLOCK_END") < out.index("; THUMBNAIL_BLOCK_START")
    assert out.index("; THUMBNAIL_BLOCK_END") < out.index("G90")


def test_thumbnail_without_header_anchor_is_bad_input():
    with pytest.raises(BadInput, match="no Orca header block"):
        add_thumbnail_block("G90\nG1 X1\n", render_top([], [], 140, 110))
