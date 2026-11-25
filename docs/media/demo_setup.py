"""Prepare the offline demo for demo.tape: a fake template and two 20 mm boxes.

Usage: uv run --project toolkit python docs/media/demo_setup.py <demo-dir>
Needs no printer and no real printer config. Set PRINT3D_HOME to <demo-dir>/home first.
"""

import sys
from pathlib import Path

import trimesh

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "toolkit" / "tests"))

from fixtures_gen import make_synthetic_template  # noqa: E402
from print3d.slicing.template import setup_template  # noqa: E402


def main(demo: Path) -> None:
    demo.mkdir(parents=True, exist_ok=True)
    pkg = make_synthetic_template(demo / "template.gcode.3mf")
    setup_template(pkg, "PLA")
    for name in ("body", "lid"):
        trimesh.creation.box(extents=(20, 20, 20)).export(demo / f"{name}.stl")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
