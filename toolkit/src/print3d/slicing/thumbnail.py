"""Top-view PNG of the plate in the filament colours, for the printer screen and package."""

from __future__ import annotations

import io

import numpy as np
from PIL import Image, ImageDraw

from print3d.slicing.project3mf import Part, read_stl


def render_top(parts: list[Part], colours: list[str], size: int, height: int | None = None) -> bytes:
    """Painter's-order top view (PNG). colours[i] is the colour of the part with filament i+1."""
    height = height or size
    img = Image.new("RGBA", (size, height), (0, 0, 0, 0))
    meshes = [(read_stl(p.stl), colours[p.filament - 1]) for p in parts]
    tris = []
    for (v, f), col in meshes:
        for t in f:
            p = v[t]
            if np.cross(p[1] - p[0], p[2] - p[0])[2] > 0:  # faces looking up
                tris.append((p[:, 2].mean(), p, col))
    if tris:
        allv = np.vstack([v for (v, _), _ in meshes])
        lo, hi = allv.min(0), allv.max(0)
        s = 0.9 * min(size / max(hi[0] - lo[0], 1e-6), height / max(hi[1] - lo[1], 1e-6))
        off = (np.array([size, height]) - s * (hi[:2] - lo[:2])) / 2
        draw = ImageDraw.Draw(img)
        for _, p, col in sorted(tris, key=lambda t: t[0]):  # low z first
            xy = [(off[0] + s * (x - lo[0]), height - off[1] - s * (y - lo[1])) for x, y, _ in p]
            draw.polygon(xy, fill=col)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()
