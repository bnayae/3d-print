import pytest
import trimesh

from print3d.errors import BadInput
from print3d.inspect import inspect_file


def box(path, extents):
    trimesh.creation.box(extents=extents).export(path)
    return path


def test_inspect_box(tmp_path):
    r = inspect_file(box(tmp_path / "b.stl", [20, 20, 20]))
    assert r["bbox_mm"] == pytest.approx([20, 20, 20], abs=0.01)
    assert r["fits_bed"] is True and r["watertight"] is True
    assert r["triangles"] == 12 and r["parts"] == 1
    assert r["volume_cm3"] == pytest.approx(8.0, abs=0.01)


def test_inspect_oversize(tmp_path):
    r = inspect_file(box(tmp_path / "big.stl", [230, 10, 10]))
    assert r["fits_bed"] is False


def test_inspect_3mf_counts_parts(tmp_path):
    big, small = trimesh.creation.box(extents=[10, 10, 10]), trimesh.creation.box(extents=[5, 5, 5])
    small.apply_translation([20, 0, 0])
    p = tmp_path / "s.3mf"
    trimesh.Scene([big, small]).export(p)
    r = inspect_file(p)
    assert r["parts"] == 2 and r["triangles"] == 24
    assert r["bbox_mm"] == pytest.approx([27.5, 10, 10], abs=0.01)


def test_inspect_missing_or_garbage(tmp_path):
    with pytest.raises(BadInput):
        inspect_file(tmp_path / "nope.stl")
    bad = tmp_path / "bad.stl"
    bad.write_text("not a mesh")
    with pytest.raises(BadInput):
        inspect_file(bad)
