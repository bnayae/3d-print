import json
import re

import numpy as np
import trimesh

from print3d import cli
from print3d.paneviews import MAX_SVG_CHARS, render_views


def _part(mesh, colour="#FFFFFF", name="Body"):
    v = np.asarray(mesh.vertices, dtype=float)
    v = v - [0, 0, v[:, 2].min()]
    return (name, colour, v, np.asarray(mesh.faces))


def _box():
    return trimesh.creation.box(extents=[40, 30, 20])


def _fills(svg: str) -> list[str]:
    return re.findall(r'fill="(#[0-9A-F]{6})"', svg)


def test_writes_nine_views_and_index(tmp_path):
    r = render_views([_part(_box(), "#C0392B")], tmp_path, "כובע", [40, 30, 20])
    svgs = sorted(p.name for p in tmp_path.glob("*.svg"))
    assert len(svgs) == 9 and r["views"] == 9 and "view-top.svg" in svgs
    index = json.loads((tmp_path / "views.json").read_text(encoding="utf-8"))
    assert index["title"] == "כובע" and index["size_mm"] == [40, 30, 20]
    assert index["parts"] == [{"name": "Body", "colour": "#C0392B"}]
    assert index["views"]["000"] == "view-000.svg" and index["views"]["top"] == "view-top.svg"
    assert sorted(index["views"]) == ["000", "045", "090", "135", "180", "225", "270", "315", "top"]


def test_size_limit(tmp_path):
    sphere = trimesh.creation.icosphere(subdivisions=5, radius=30)  # 20,480 faces
    render_views([_part(sphere)], tmp_path, "s", [60, 60, 60])
    for p in tmp_path.glob("*.svg"):
        assert len(p.read_text(encoding="utf-8")) < MAX_SVG_CHARS


def test_same_viewbox(tmp_path):
    render_views([_part(_box())], tmp_path, "b", [40, 30, 20])
    for p in tmp_path.glob("*.svg"):
        assert 'viewBox="0 0 800 800"' in p.read_text(encoding="utf-8")


def test_shaded_colour(tmp_path):
    render_views([_part(_box(), "#FFFFFF")], tmp_path, "b", [40, 30, 20])
    fills = _fills((tmp_path / "view-045.svg").read_text(encoding="utf-8"))
    assert fills and any(f != "#FFFFFF" for f in fills)


def test_fills_keep_the_part_hue(tmp_path):
    render_views([_part(_box(), "#C0392B")], tmp_path, "b", [40, 30, 20])
    for f in _fills((tmp_path / "view-045.svg").read_text(encoding="utf-8")):
        r, g, b = (int(f[i:i + 2], 16) for i in (1, 3, 5))
        assert r >= g and r >= b


def test_deterministic(tmp_path):
    render_views([_part(_box())], tmp_path / "a", "b", [40, 30, 20])
    render_views([_part(_box())], tmp_path / "b", "b", [40, 30, 20])
    for p in (tmp_path / "a").glob("*.svg"):
        assert p.read_bytes() == (tmp_path / "b" / p.name).read_bytes()


def test_build_viewer_writes_pane_views(tmp_path, capsys):
    stl = tmp_path / "coin.stl"
    trimesh.creation.cylinder(radius=30, height=5, sections=64).export(stl)
    out = tmp_path / "preview" / "viewer.html"
    code = cli.main(["preview", "--part", f"{stl}:Coin:1", "--colour", "#161616", "-o", str(out)])
    env = json.loads(capsys.readouterr().out)
    assert code == 0, env.get("error")
    assert (tmp_path / "preview" / "pane" / "views.json").is_file()
    assert env["outputs"]["pane_views"]["views"] == 9
