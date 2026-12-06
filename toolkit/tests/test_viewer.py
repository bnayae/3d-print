import base64
import json
import re

import numpy as np
import pytest
import trimesh

from print3d import cli
from print3d.viewer import MAX_PAGE_BYTES, simplify


def _model_json(html: str) -> dict:
    m = re.search(r'<script type="application/json" id="model">(.*?)</script>', html, re.S)
    assert m, "model data block missing"
    return json.loads(m.group(1))


def test_simplify_reduces_faces_and_keeps_bounds():
    mesh = trimesh.creation.icosphere(subdivisions=6, radius=20)  # 81,920 faces
    v, f = simplify(np.asarray(mesh.vertices), np.asarray(mesh.faces), 5000)
    assert 1000 < len(f) <= 5000
    assert np.allclose(v.min(0), mesh.vertices.min(0), atol=1.5)
    assert np.allclose(v.max(0), mesh.vertices.max(0), atol=1.5)
    assert f.max() < len(v) and (f[:, 0] != f[:, 1]).all()


def test_simplify_leaves_small_meshes_alone():
    mesh = trimesh.creation.box(extents=[10, 10, 10])
    v, f = simplify(np.asarray(mesh.vertices), np.asarray(mesh.faces), 5000)
    assert len(f) == len(mesh.faces)


def test_preview_cli_writes_viewer_page(tmp_path, capsys):
    stl = tmp_path / "coin.stl"
    trimesh.creation.cylinder(radius=30, height=5, sections=64).export(stl)
    build = tmp_path / "build.json"
    build.write_text(json.dumps({"seconds": 3600, "total_g": 20.0, "scale": 1.0}))
    out = tmp_path / "preview" / "viewer.html"
    code = cli.main(["preview", "--part", f"{stl}:Coin:1", "--colour", "#161616", "--title", "Medusa <coin>",
                     "--credit", "by Someone, CC BY-NC", "--build", str(build), "-o", str(out)])
    env = json.loads(capsys.readouterr().out)
    assert code == 0, env.get("error")
    html = out.read_text(encoding="utf-8")
    assert len(html.encode()) < MAX_PAGE_BYTES
    assert "<title>Medusa &lt;coin&gt;</title>" in html
    data = _model_json(html)
    assert data["bed"] == [220, 220, 220] and data["estimate"]["total_g"] == 20.0
    assert data["credit"] == "by Someone, CC BY-NC"
    part = data["parts"][0]
    assert part["colour"] == "#161616" and part["name"] == "Coin"
    pos = np.frombuffer(base64.b64decode(part["positions"]), dtype="<f4").reshape(-1, 3)
    idx = np.frombuffer(base64.b64decode(part["indices"]), dtype="<u4")
    assert idx.max() < len(pos) and pos[:, 2].min() == pytest.approx(0, abs=1e-4)
    assert np.ptp(pos[:, 0]) == pytest.approx(60, abs=0.5)
    assert env["outputs"]["triangles"] == len(idx) // 3
    # the print pane shows no model pictures any more, so none are drawn
    assert "pane_views" not in env["outputs"] and not (out.parent / "pane").exists()


def test_preview_cli_escapes_script_breakers(tmp_path, capsys):
    stl = tmp_path / "a.stl"
    trimesh.creation.box(extents=[5, 5, 5]).export(stl)
    out = tmp_path / "v.html"
    code = cli.main(["preview", "--part", f"{stl}:X:1", "--colour", "#FF0000",
                     "--credit", "</script><script>alert(1)</script>", "-o", str(out)])
    assert code == 0
    html = out.read_text(encoding="utf-8")
    assert "<script>alert(1)" not in html
    assert _model_json(html)["credit"] == "</script><script>alert(1)</script>"


def test_preview_refuses_part_without_colour(tmp_path, capsys):
    stl = tmp_path / "a.stl"
    trimesh.creation.box(extents=[5, 5, 5]).export(stl)
    code = cli.main(["preview", "--part", f"{stl}:X:2", "--colour", "#FF0000", "-o", str(tmp_path / "v.html")])
    assert code == 2 and "colour" in json.loads(capsys.readouterr().out)["hint"]
