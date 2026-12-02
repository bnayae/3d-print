"""Shaded pictures of a print for the print pane: 8 around, from above and from below.

The pane in VS Code draws an SVG as an image but runs no WebGL, so the model is rendered
here. Each view is a small PNG (full detail: thin walls keep their faces) wrapped in an SVG,
flat-shaded and drawn far to near, with one shared scale so turning never zooms.
"""

from __future__ import annotations

import base64
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from print3d.slicing.project3mf import BUILD_VOLUME
from print3d.viewer import simplify

AZIMUTHS = tuple(range(0, 360, 45))
ELEVATION = 25
MAX_SVG_CHARS = 120_000
TRIANGLES = 60_000      # shared by all parts; enough that thin walls survive simplification
OUT = 400               # picture size in pixels
SUPER = 2               # drawn at twice the size, then reduced, for smooth edges
COLOURS = (96, 64, 40)  # palette sizes tried until the file fits
_Z = np.array([0.0, 0.0, 1.0])
_BED_RGBA = (154, 160, 166, 255)


def _camera(azimuth: float, elevation: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(towards camera, screen right, screen up) for an orthographic view."""
    a, e = np.radians(azimuth), np.radians(elevation)
    c = np.array([np.cos(e) * np.sin(a), -np.cos(e) * np.cos(a), np.sin(e)])
    right = np.cross(-c, _Z)
    right = np.array([1.0, 0.0, 0.0]) if np.linalg.norm(right) < 1e-9 else right / np.linalg.norm(right)
    up = np.cross(right, -c)
    return c, right, up / np.linalg.norm(up)


def _draw(parts, azimuth: float, elevation: float, centre: np.ndarray, scale: float) -> Image.Image:
    size = OUT * SUPER
    c, right, up = _camera(azimuth, elevation)
    # A key light above and to one side of the viewer, so faces turned different ways read apart.
    light = 0.5 * c + 0.7 * up - 0.5 * right
    light /= np.linalg.norm(light)

    def xy(p: np.ndarray) -> np.ndarray:
        q = p - centre
        return np.stack([size / 2 + scale * q @ right, size / 2 - scale * q @ up], axis=-1)

    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    bed = BUILD_VOLUME / 2
    corners = xy(np.array([[-bed, -bed, 0], [bed, -bed, 0], [bed, bed, 0], [-bed, bed, 0]], dtype=float))
    draw.polygon([tuple(p) for p in corners], outline=_BED_RGBA, width=2 * SUPER)

    tris, depth, fills = [], [], []
    for colour, v, f in parts:
        p = v[f]
        n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        length = np.linalg.norm(n, axis=1)
        keep = length > 1e-12
        p, n = p[keep], n[keep] / length[keep, None]
        # Simplification can flip a face, so each face is turned toward the camera before it is lit
        # (two-sided, no culling: culling would punch holes; the far-to-near order hides the rest).
        n = n * np.where(n @ c < 0, -1.0, 1.0)[:, None]
        shade = 0.3 + 0.7 * np.clip(n @ light, 0, 1)
        base = np.array([int(colour[i:i + 2], 16) for i in (1, 3, 5)], dtype=float)
        tris.append(xy(p))
        depth.append(p.mean(axis=1) @ c)
        fills.append(np.rint(base[None, :] * shade[:, None]).astype(int))
    if tris:
        all_tris, all_fills = np.concatenate(tris), np.concatenate(fills)
        for i in np.argsort(np.concatenate(depth), kind="stable"):  # far first
            r, g, b = (int(x) for x in all_fills[i])
            draw.polygon([tuple(pt) for pt in all_tris[i]], fill=(r, g, b, 255))
    return img.resize((OUT, OUT), Image.Resampling.LANCZOS)


# A soft studio backdrop baked into each picture, so it reads the same in light and dark editors.
_BACKDROP = ('<defs><radialGradient id="g" cx="50%" cy="30%" r="80%"><stop offset="0" stop-color="#f7f7f5"/>'
             '<stop offset="1" stop-color="#e1e0dc"/></radialGradient><radialGradient id="s">'
             '<stop offset="0" stop-color="#000" stop-opacity=".2"/><stop offset="1" stop-color="#000" stop-opacity="0"/>'
             f'</radialGradient></defs><rect width="{OUT}" height="{OUT}" rx="16" fill="url(#g)"/>')
_FLOOR = f'<ellipse cx="{OUT / 2:g}" cy="{OUT * 0.8:g}" rx="{OUT * 0.33:g}" ry="{OUT * 0.055:g}" fill="url(#s)"/>'


def _svg(img: Image.Image, floor: bool = True) -> str:
    """The picture as an SVG: the studio backdrop, a floor shadow for side views, and one PNG,
    as small as the palette allows."""
    for colours in COLOURS:
        buf = io.BytesIO()
        img.quantize(colors=colours, method=Image.Quantize.FASTOCTREE).save(buf, format="PNG", optimize=True)
        data = base64.b64encode(buf.getvalue()).decode("ascii")
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {OUT} {OUT}" width="{OUT}" height="{OUT}">'
               f'{_BACKDROP}{_FLOOR if floor else ""}'
               f'<image width="{OUT}" height="{OUT}" href="data:image/png;base64,{data}"/></svg>')
        if len(svg) < MAX_SVG_CHARS:
            return svg
    return svg


def render_views(parts: list[tuple[str, str, np.ndarray, np.ndarray]], out_dir: Path, title: str,
                 size_mm: list[float]) -> dict:
    """Write view-000.svg … view-315.svg, view-top.svg, view-bottom.svg and views.json; parts are
    (name, "#RRGGBB", vertices centred on the bed with z >= 0, faces)."""
    allv = np.vstack([v for _, _, v, _ in parts])
    centre = (allv.min(0) + allv.max(0)) / 2
    radius = max(float(np.linalg.norm(allv - centre, axis=1).max()), 1.0)
    scale = (OUT * SUPER * 0.45) / radius
    total = sum(len(f) for *_, f in parts)
    views = [(f"{a:03d}", a, ELEVATION) for a in AZIMUTHS] + [("top", 0, 90), ("bottom", 0, -90)]

    simple = []
    for _, colour, v, f in parts:
        sv, sf = simplify(v, f, max(50, int(TRIANGLES * len(f) / total)))
        simple.append((colour.upper(), sv, sf))

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for key, a, e in views:
        picture = _svg(_draw(simple, a, e, centre, scale), floor=abs(e) < 90)
        (out_dir / f"view-{key}.svg").write_text(picture, encoding="utf-8")
    index = {"title": title, "size_mm": size_mm,
             "parts": [{"name": name, "colour": colour.upper()} for name, colour, _, _ in parts],
             "views": {key: f"view-{key}.svg" for key, _, _ in views}}
    (out_dir / "views.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"dir": str(out_dir), "views": len(views), "triangles": sum(len(f) for _, _, f in simple)}
