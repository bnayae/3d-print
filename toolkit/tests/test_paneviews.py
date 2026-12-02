import base64
import io
import json
import re

import numpy as np
import trimesh
from PIL import Image

from print3d import cli
from print3d.paneviews import MAX_SVG_CHARS, render_views

KEYS = ["000", "045", "090", "135", "180", "225", "270", "315", "bottom", "top"]


def _part(mesh, colour="#FFFFFF", name="Body", lift=0.0):
    v = np.asarray(mesh.vertices, dtype=float)
    v = v - [0, 0, v[:, 2].min() - lift]
    return (name, colour, v, np.asarray(mesh.faces))


def _box(extents=(40, 30, 20)):
    return trimesh.creation.box(extents=list(extents))


def _png(svg: str) -> np.ndarray:
    m = re.search(r'href="data:image/png;base64,([^"]+)"', svg)
    assert m, "no embedded PNG"
    return np.asarray(Image.open(io.BytesIO(base64.b64decode(m.group(1)))).convert("RGBA")).astype(int)


def _model_pixels(img: np.ndarray) -> np.ndarray:
    """Opaque, coloured pixels (drops the transparent ground and the grey bed outline)."""
    rgb, a = img[..., :3], img[..., 3]
    grey = (rgb.max(-1) - rgb.min(-1) < 12) & (np.abs(rgb.mean(-1) - 158) < 20)
    return rgb[(a > 200) & ~grey]


def test_writes_ten_views_and_index(tmp_path):
    r = render_views([_part(_box(), "#C0392B")], tmp_path, "כובע", [40, 30, 20])
    assert sorted(p.name for p in tmp_path.glob("*.svg")) == sorted(f"view-{k}.svg" for k in KEYS)
    assert r["views"] == 10
    index = json.loads((tmp_path / "views.json").read_text(encoding="utf-8"))
    assert index["title"] == "כובע" and index["size_mm"] == [40, 30, 20]
    assert index["parts"] == [{"name": "Body", "colour": "#C0392B"}]
    assert sorted(index["views"]) == sorted(KEYS) and index["views"]["bottom"] == "view-bottom.svg"


def test_picture_is_an_embedded_png(tmp_path):
    render_views([_part(_box())], tmp_path, "b", [40, 30, 20])
    svg = (tmp_path / "view-045.svg").read_text(encoding="utf-8")
    assert 'viewBox="0 0 400 400"' in svg and "<image" in svg
    img = _png(svg)
    assert img.shape[:2] == (400, 400)
    assert img[0, 0, 3] == 0, "the ground is transparent"


def test_size_limit(tmp_path):
    sphere = trimesh.creation.icosphere(subdivisions=5, radius=30)  # 20,480 faces
    render_views([_part(sphere)], tmp_path, "s", [60, 60, 60])
    for p in tmp_path.glob("*.svg"):
        assert len(p.read_text(encoding="utf-8")) < MAX_SVG_CHARS


def test_shaded(tmp_path):
    render_views([_part(_box(), "#FFFFFF")], tmp_path, "b", [40, 30, 20])
    px = _model_pixels(_png((tmp_path / "view-045.svg").read_text(encoding="utf-8")))
    assert len(px) > 1000
    assert px.mean(-1).std() > 10, "faces facing different ways get different shades"


def test_keeps_the_part_hue(tmp_path):
    render_views([_part(_box(), "#C0392B")], tmp_path, "b", [40, 30, 20])
    px = _model_pixels(_png((tmp_path / "view-045.svg").read_text(encoding="utf-8")))
    assert len(px) > 1000 and ((px[:, 0] >= px[:, 1]) & (px[:, 0] >= px[:, 2])).mean() > 0.97


def test_bottom_view_sees_the_base(tmp_path):
    base = _part(_box((40, 30, 2)), "#067749", "Base")
    top = _part(_box((40, 30, 18)), "#FFFFFF", "Top", lift=2.0)
    render_views([base, top], tmp_path, "b", [40, 30, 20])
    below = _model_pixels(_png((tmp_path / "view-bottom.svg").read_text(encoding="utf-8")))
    above = _model_pixels(_png((tmp_path / "view-top.svg").read_text(encoding="utf-8")))
    assert (below[:, 1] > below[:, 0] + 20).mean() > 0.9, "from below the green base fills the view"
    assert (np.abs(above[:, 1] - above[:, 0]) < 12).mean() > 0.9, "from above the white top fills the view"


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
    assert env["outputs"]["pane_views"]["views"] == 10


def test_studio_backdrop(tmp_path):
    render_views([_part(_box())], tmp_path, "b", [40, 30, 20])
    svg = (tmp_path / "view-045.svg").read_text(encoding="utf-8")
    assert "radialGradient" in svg and "<ellipse" in svg
    assert svg.index("<ellipse") < svg.index("<image"), "the floor shadow sits under the model"
