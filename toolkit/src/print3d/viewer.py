"""3D viewer page for a print: the parts on the AD5X bed, with free scaling and fit-to-bed.

The page is self-contained HTML (three.js from a pinned CDN, the mesh embedded as base64),
so it works as a claude.ai Artifact and as a local file. Large meshes are simplified for
display only; the print always uses the full mesh.
"""

from __future__ import annotations

import base64
import html
import json
from importlib import resources
from pathlib import Path

import numpy as np

from print3d.errors import BadInput
from print3d.slicing.project3mf import BUILD_VOLUME, Filament, Part, read_stl

MAX_PAGE_BYTES = 15_000_000  # the Artifact limit is 16 MB; keep headroom
DEFAULT_TRIANGLES = 300_000  # whole plate, shared between parts by size


def _cluster(v: np.ndarray, f: np.ndarray, cell: float) -> tuple[np.ndarray, np.ndarray]:
    keys = np.floor((v - v.min(0)) / cell).astype(np.int64)
    _, inverse, counts = np.unique(keys, axis=0, return_inverse=True, return_counts=True)
    inverse = inverse.reshape(-1)
    nv = np.zeros((len(counts), 3))
    for axis in range(3):
        nv[:, axis] = np.bincount(inverse, weights=v[:, axis], minlength=len(counts)) / counts
    nf = inverse[f]
    keep = (nf[:, 0] != nf[:, 1]) & (nf[:, 1] != nf[:, 2]) & (nf[:, 0] != nf[:, 2])
    nf = nf[keep]
    _, first = np.unique(np.sort(nf, axis=1), axis=0, return_index=True)
    return nv, nf[np.sort(first)]


def simplify(v: np.ndarray, f: np.ndarray, target: int) -> tuple[np.ndarray, np.ndarray]:
    """Vertex clustering: merge vertices on a grid whose cell size gives at most `target` faces."""
    if len(f) <= target:
        return v, f
    lo, hi = 0.0, float(np.ptp(v, axis=0).max())
    best = _cluster(v, f, hi)
    for _ in range(14):
        mid = (lo + hi) / 2
        cand = _cluster(v, f, mid)
        if len(cand[1]) > target:
            lo = mid
        else:
            hi, best = mid, cand
    return best


def _b64(a: np.ndarray, dtype: str) -> str:
    return base64.b64encode(np.ascontiguousarray(a, dtype=dtype).tobytes()).decode("ascii")


def _json_for_script(obj: dict) -> str:
    # JSON inside <script>: escape '<' so no text can close the tag early.
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def build_viewer(
    parts: list[Part], filaments: list[Filament], out: Path, title: str = "",
    credit: str = "", build: Path | None = None, triangles: int = DEFAULT_TRIANGLES,
) -> dict:
    for p in parts:
        if not 1 <= p.filament <= len(filaments):
            raise BadInput(f"Part {p.name!r} uses filament {p.filament}, but only {len(filaments)} --colour given",
                           hint="Give one --colour per filament, in order.")
    meshes = [read_stl(p.stl) for p in parts]
    allv = np.vstack([v for v, _ in meshes])
    lo, hi = allv.min(0), allv.max(0)
    centre = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
    total_faces = sum(len(f) for _, f in meshes)

    out_parts, shown = [], 0
    for (v, f), part in zip(meshes, parts):
        budget = max(2000, int(triangles * len(f) / total_faces))
        sv, sf = simplify(v - centre, f, budget)
        shown += len(sf)
        out_parts.append({
            "name": part.name,
            "colour": filaments[part.filament - 1].colour.upper(),
            "positions": _b64(sv, "<f4"),
            "indices": _b64(sf.reshape(-1), "<u4"),
        })

    estimate = None
    if build is not None:
        try:
            info = json.loads(Path(build).read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise BadInput(f"Cannot read build info {build}: {e}", hint="Pass print/build.json from 3dp build.") from e
        s = info.get("scale", 1.0)
        estimate = {"seconds": info.get("seconds"), "total_g": info.get("total_g"),
                    "scale": s if isinstance(s, list) else [s, s, s]}

    data = {
        "title": title or Path(parts[0].stl).stem,
        "credit": credit,
        "bed": [int(BUILD_VOLUME)] * 3,
        "size_mm": [round(float(x), 3) for x in (hi - lo)],
        "estimate": estimate,
        "parts": out_parts,
    }
    page = resources.files("print3d").joinpath("viewer_page.html").read_text(encoding="utf-8")
    page = page.replace("__TITLE__", html.escape(data["title"]), 1)
    page = page.replace("__MODEL_JSON__", _json_for_script(data), 1)
    if len(page.encode("utf-8")) > MAX_PAGE_BYTES:
        raise BadInput("The viewer page is too large", hint="Retry with fewer --triangles, e.g. --triangles 150000.")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    from print3d.paneviews import render_views  # paneviews uses simplify() from here

    pane = render_views([(part.name, filaments[part.filament - 1].colour, v - centre, f)
                         for (v, f), part in zip(meshes, parts)],
                        out.parent / "pane", data["title"], data["size_mm"])
    return {"viewer": str(out), "triangles": shown, "original_triangles": int(total_faces),
            "size_mm": data["size_mm"], "pane_views": pane}
