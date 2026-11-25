"""Mesh inspection for STL and 3MF files."""

from __future__ import annotations

from pathlib import Path

import trimesh

from print3d.errors import BadInput
from print3d.slicing.project3mf import BUILD_VOLUME


def inspect_file(path: Path) -> dict:
    """Mesh stats. For our own project 3MFs triangle/volume counts may be inflated
    (trimesh double-counts nested components); extents and fits_bed are unaffected."""
    path = Path(path)
    if not path.is_file():
        raise BadInput(f"No such file: {path}", hint="Give the path to an .stl or .3mf file.")
    try:
        if path.suffix.lower() == ".3mf":
            scene = trimesh.load(path, force="scene")
            meshes = [g for g in scene.geometry.values() if isinstance(g, trimesh.Trimesh)]
            mesh = scene.to_geometry() if meshes else None
            parts = len(meshes)
        else:
            mesh = trimesh.load(path, force="mesh", file_type=path.suffix.lstrip(".").lower() or None)
            parts = 1
    except Exception as e:  # trimesh raises many types for malformed input
        raise BadInput(f"Cannot read {path.name} as a mesh: {e}", hint="Use a valid binary or ASCII STL, or a 3MF.") from e
    if mesh is None or len(getattr(mesh, "faces", [])) == 0:
        raise BadInput(f"{path.name} contains no triangles", hint="Use a valid binary or ASCII STL, or a 3MF.")
    extents = [round(float(e), 3) for e in mesh.extents]
    return {
        "triangles": int(len(mesh.faces)),
        "bbox_mm": extents,
        "fits_bed": all(e <= BUILD_VOLUME for e in extents),
        "watertight": bool(mesh.is_watertight),
        "volume_cm3": round(float(abs(mesh.volume)) / 1000.0, 3) if mesh.is_watertight else None,
        "parts": parts,
    }
