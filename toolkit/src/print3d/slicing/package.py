"""Wrap Orca's sliced plate_1.gcode in a .gcode.3mf the AD5X lists and prints.

The CLI slices but cannot write the package. The AD5X refuses to index (tool count 0) a
package whose layout differs from Orca's own, so we start from the user's template package
and replace only the G-code, its md5, slice_info, plate_1.json, filament_sequence.json and
the thumbnails. Every other member stays byte-identical, in the template's order.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import quoteattr

import numpy as np

from print3d.errors import BadInput
from print3d.slicing.project3mf import Filament, Part, read_stl
from print3d.slicing.template import Template
from print3d.slicing.thumbnail import render_top

# The header-end anchor line, tolerant of CRLF, trailing blanks and any number of blank lines.
_HEADER_END_RE = re.compile(r"^; HEADER_BLOCK_END[ \t]*(?:\r?\n|\Z)(?:[ \t]*\r?\n)*", re.M)
_TIME_RE = re.compile(r"(?:(\d+)d)?\s*(?:(\d+)h)?\s*(?:(\d+)m)?\s*(?:(\d+)s)?")


@dataclass
class GcodeHeader:
    seconds: int
    used_m: list[float]
    used_g: list[float]
    total_g: float


def add_thumbnail_block(gcode_text: str, png: bytes) -> str:
    """Embed a 140x110 thumbnail the way Orca's GUI does (the AD5X needs it); idempotent."""
    if "; THUMBNAIL_BLOCK_START" in gcode_text:
        return gcode_text
    anchor = _HEADER_END_RE.search(gcode_text)
    if anchor is None:
        raise BadInput(
            "this G-code has no Orca header block, so the printer won't list it",
            hint="Slice with OrcaSlicer (3dp slice) so the G-code carries its header block.",
        )
    nl = "\r\n" if "\r\n" in anchor.group(0) else "\n"
    b64 = base64.b64encode(png).decode()
    lines = "".join(f"; {b64[i:i + 78]}\n" for i in range(0, len(b64), 78))
    block = (
        f"; THUMBNAIL_BLOCK_START\n\n;\n; thumbnail begin 140x110 {len(b64)}\n{lines}"
        "; thumbnail end\n; THUMBNAIL_BLOCK_END\n\n"
    ).replace("\n", nl)
    out = gcode_text[: anchor.start()] + f"; HEADER_BLOCK_END{nl}{nl}" + block + gcode_text[anchor.end():]
    if "; THUMBNAIL_BLOCK_START" not in out:
        raise BadInput("could not embed the thumbnail block in the G-code")
    return out


def parse_header(gcode_text: str) -> GcodeHeader:
    def head(key: str) -> str:
        m = re.search(rf"^; {re.escape(key)} = (.*)$", gcode_text, re.M)
        if not m:
            raise BadInput("this G-code has no Orca header block")
        return m.group(1).strip()

    try:
        t = _TIME_RE.fullmatch(head("estimated printing time (normal mode)"))
        if not t or not any(t.groups()):
            raise ValueError("time")
        d, h, m, s = (int(x or 0) for x in t.groups())
        return GcodeHeader(
            seconds=((d * 24 + h) * 60 + m) * 60 + s,
            used_m=[float(x) / 1000 for x in head("filament used [mm]").split(",")],
            used_g=[float(x) for x in head("filament used [g]").split(",")],
            total_g=float(head("total filament used [g]")),
        )
    except ValueError as e:
        raise BadInput("this G-code has no Orca header block") from e


def slice_info_xml(header: GcodeHeader, filaments: list[Filament], object_name: str, orca_version: str) -> str:
    """slice_info.config in Orca's layout: the AD5X reads it with a line parser."""
    n = len(filaments)
    if len(header.used_m) < n or len(header.used_g) < n:
        raise BadInput(
            f"G-code reports {len(header.used_m)} filament(s) but {n} are defined",
            hint="Slice with the same filaments that are given here.",
        )
    # tray_info_idx and X-BBL-Client-Version are file-format identifiers the printer needs in order
    # to accept the package; they are not slicing or filament preset values.
    L = [
        '<?xml version="1.0" encoding="UTF-8"?>', "<config>", "  <header>",
        '    <header_item key="X-BBL-Client-Type" value="slicer"/>',
        '    <header_item key="X-BBL-Client-Version" value="02.08.01.55"/>',
        f'    <header_item key="OrcaSlicer-Version" value={quoteattr(orca_version)}/>', "  </header>", "  <plate>",
    ]
    meta = [
        ("index", "1"), ("extruder_type", "0"), ("nozzle_volume_type", "0"),
        ("printer_model_id", "Flashforge-AD5X"), ("nozzle_diameters", "0.4"),
        ("timelapse_type", "0"), ("prediction", str(header.seconds)), ("weight", f"{header.total_g:.2f}"),
        ("first_layer_time", "120.000000"), ("outside", "false"), ("support_used", "false"),
        ("label_object_enabled", "true"), ("enable_filament_dynamic_map", "false"),
        ("has_filament_switcher", "false"), ("filament_maps", " ".join(["1"] * n)),
        ("limit_filament_maps", "0"),
    ]
    L += [f'    <metadata key="{k}" value="{v}"/>' for k, v in meta]
    L.append(f'    <object identify_id="100" name={quoteattr(object_name)} skipped="false" />')
    L += [
        f'    <filament id="{i + 1}" tray_info_idx="OFJ3F2jm" type={quoteattr(f.material)} '
        f'color={quoteattr(f.colour)} used_m="{header.used_m[i]:.2f}" used_g="{header.used_g[i]:.2f}" '
        'group_id="0" nozzle_diameter="0.40" volume_type="Standard" used_for_object="true" '
        'used_for_support="false"/>'
        for i, f in enumerate(filaments)
    ]
    L += [
        '    <nozzle id="0" extruder_id="1" nozzle_diameter="0.4" volume_type="Standard"/>',
        "    <layer_filament_lists>",
        f'      <layer_filament_list filament_list="{" ".join(str(i) for i in range(n))}" layer_ranges="0 40" />',
        "    </layer_filament_lists>", "  </plate>", "</config>",
    ]
    return "\n".join(L) + "\n"


def package_gcode(
    gcode: Path,
    parts: list[Part],
    filaments: list[Filament],
    template: Template,
    out: Path,
    object_name: str,
    bed_centre: tuple[float, float] = (110.0, 110.0),
) -> Path:
    colours = [f.colour for f in filaments]
    text = add_thumbnail_block(Path(gcode).read_text(encoding="utf-8"), render_top(parts, colours, 140, 110))
    header = parse_header(text)
    n = len(filaments)
    with zipfile.ZipFile(template.package_path) as src:
        files = {i.filename: src.read(i.filename) for i in src.infolist()}
    pj = json.loads(files["Metadata/plate_1.json"])
    allv = np.vstack([read_stl(p.stl)[0] for p in parts])
    lo, hi = allv.min(0), allv.max(0)
    cx, cy = bed_centre
    w, h = hi[0] - lo[0], hi[1] - lo[1]
    bbox = [cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2]
    first = (pj.get("bbox_objects") or [{}])[0]
    pj.update(
        bbox_all=bbox, filament_colors=colours, filament_ids=list(range(n)),
        bbox_objects=[{**first, "bbox": bbox, "id": 100, "name": object_name}],
    )
    big, small = render_top(parts, colours, 512), render_top(parts, colours, 128)
    gbytes = text.encode()
    files.update({
        "Metadata/plate_1.gcode": gbytes,
        "Metadata/plate_1.gcode.md5": hashlib.md5(gbytes).hexdigest().upper().encode(),
        "Metadata/slice_info.config": slice_info_xml(header, filaments, object_name, template.orca_version).encode(),
        "Metadata/plate_1.json": json.dumps(pj).encode(),
        "Metadata/filament_sequence.json": json.dumps(
            {"plate_1": {"nozzle_sequence": [0], "optimal_assignment": [0], "sequence": list(range(1, n + 1))}}
        ).encode(),
        "Metadata/plate_1.png": big, "Metadata/plate_no_light_1.png": big,
        "Metadata/top_1.png": big, "Metadata/pick_1.png": big, "Metadata/plate_1_small.png": small,
    })
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name in template.file_order:
            z.writestr(name, files[name])
    return out
