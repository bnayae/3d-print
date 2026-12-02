"""Shaded SVG pictures of a print for the print pane (8 around + top).

The pane in VS Code can draw an SVG but no WebGL, so the model is pre-rendered here: a
simplified mesh, flat-shaded, painter's-sorted, one shared scale so turning never zooms.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from print3d.slicing.project3mf import BUILD_VOLUME
from print3d.viewer import simplify

AZIMUTHS = tuple(range(0, 360, 45))
ELEVATION = 25
MAX_SVG_CHARS = 120_000
TRIANGLES = 2500
SIZE = 800
LEVELS = 16
_Z = np.array([0.0, 0.0, 1.0])


def _camera(azimuth: float, elevation: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(towards camera, screen right, screen up) for an orthographic view."""
    a, e = np.radians(azimuth), np.radians(elevation)
    c = np.array([np.cos(e) * np.sin(a), -np.cos(e) * np.cos(a), np.sin(e)])
    right = np.cross(-c, _Z)
    right = np.array([1.0, 0.0, 0.0]) if np.linalg.norm(right) < 1e-9 else right / np.linalg.norm(right)
    up = np.cross(right, -c)
    return c, right, up / np.linalg.norm(up)


def _d(dx: int, dy: int) -> str:
    """A relative move, short: a minus sign separates numbers without a space."""
    return f"{dx}{dy}" if dy < 0 else f"{dx} {dy}"


def _hex(rgb: np.ndarray) -> str:
    return "#" + "".join(f"{int(x):02X}" for x in rgb)


def _svg(parts, azimuth: float, elevation: float, centre: np.ndarray, scale: float) -> str:
    c, right, up = _camera(azimuth, elevation)
    light = c * np.cos(np.radians(30)) + up * np.sin(np.radians(30))
    light /= np.linalg.norm(light)

    def xy(p: np.ndarray) -> np.ndarray:
        q = p - centre
        return np.rint(np.stack([SIZE / 2 + scale * q @ right, SIZE / 2 - scale * q @ up], axis=-1)).astype(int)

    bed = BUILD_VOLUME / 2
    corners = xy(np.array([[-bed, -bed, 0], [bed, -bed, 0], [bed, bed, 0], [-bed, bed, 0]], dtype=float))
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SIZE} {SIZE}" width="{SIZE}" height="{SIZE}">',
           '<path fill="none" stroke="#9AA0A6" stroke-width="2" d="M'
           + "L".join(f"{x} {y}" for x, y in corners) + 'Z"/>']

    tris, depth, fills = [], [], []
    for colour, v, f in parts:
        p = v[f]  # (n, 3, 3)
        n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        length = np.linalg.norm(n, axis=1)
        # Two-sided: simplification can flip a face's winding, and culling would punch holes.
        # The far-to-near drawing order hides what is behind.
        keep = length > 1e-12
        p, n = p[keep], n[keep] / length[keep, None]
        shade = 0.35 + 0.65 * np.abs(n @ light)
        shade = np.round(shade * (LEVELS - 1)) / (LEVELS - 1)
        base = np.array([int(colour[i:i + 2], 16) for i in (1, 3, 5)], dtype=float)
        tris.append(xy(p))
        depth.append(p.mean(axis=1) @ c)
        fills.extend(_hex(np.rint(base * s)) for s in shade)
    if tris:
        tris_a, depth_a = np.concatenate(tris), np.concatenate(depth)
        order = np.argsort(depth_a, kind="stable")  # far first
        run_fill, run = None, []
        for i in order:
            fill = fills[i]
            if fill != run_fill and run:
                out.append(f'<path fill="{run_fill}" stroke="{run_fill}" stroke-width="0.6" '
                           f'stroke-linejoin="round" d="{"".join(run)}"/>')
                run = []
            run_fill = fill
            (x0, y0), (x1, y1), (x2, y2) = tris_a[i]
            run.append(f"M{x0} {y0}l{_d(x1 - x0, y1 - y0)}l{_d(x2 - x1, y2 - y1)}z")
        if run:
            out.append(f'<path fill="{run_fill}" stroke="{run_fill}" stroke-width="0.6" '
                       f'stroke-linejoin="round" d="{"".join(run)}"/>')
    out.append("</svg>")
    return "\n".join(out)


def render_views(parts: list[tuple[str, str, np.ndarray, np.ndarray]], out_dir: Path, title: str,
                 size_mm: list[float]) -> dict:
    """Write view-000.svg … view-315.svg, view-top.svg and views.json; parts are
    (name, "#RRGGBB", vertices centred on the bed with z >= 0, faces)."""
    allv = np.vstack([v for _, _, v, _ in parts])
    centre = (allv.min(0) + allv.max(0)) / 2
    radius = max(float(np.linalg.norm(allv - centre, axis=1).max()), 1.0)
    scale = (SIZE * 0.45) / radius
    total = sum(len(f) for *_, f in parts)
    views = [(f"{a:03d}", a, ELEVATION) for a in AZIMUTHS] + [("top", 0, 90)]

    budget = TRIANGLES
    while True:
        simple = []
        for _, colour, v, f in parts:
            sv, sf = simplify(v, f, max(50, int(budget * len(f) / total)))
            simple.append((colour.upper(), sv, sf))
        svgs = {key: _svg(simple, a, e, centre, scale) for key, a, e in views}
        if max(len(s) for s in svgs.values()) < MAX_SVG_CHARS or budget < 200:
            break
        budget = int(budget * 0.7)

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for key, text in svgs.items():
        (out_dir / f"view-{key}.svg").write_text(text, encoding="utf-8")
    index = {"title": title, "size_mm": size_mm,
             "parts": [{"name": name, "colour": colour.upper()} for name, colour, _, _ in parts],
             "views": {key: f"view-{key}.svg" for key, _, _ in views}}
    (out_dir / "views.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"dir": str(out_dir), "views": len(views), "triangles": sum(len(f) for _, _, f in simple)}
