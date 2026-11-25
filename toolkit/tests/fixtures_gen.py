"""Synthetic stand-ins for slicer packages. All content is our own placeholder text."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path

from PIL import Image

MEMBERS = [
    "[Content_Types].xml",
    "Metadata/plate_1.png",
    "Metadata/plate_1_small.png",
    "Metadata/plate_no_light_1.png",
    "Metadata/top_1.png",
    "Metadata/pick_1.png",
    "Metadata/plate_1.json",
    "3D/3dmodel.model",
    "Metadata/project_settings.config",
    "Metadata/plate_1.gcode.md5",
    "Metadata/plate_1.gcode",
    "Metadata/_rels/model_settings.config.rels",
    "Metadata/model_settings.config",
    "Metadata/slice_info.config",
    "Metadata/filament_sequence.json",
    "_rels/.rels",
]

_XML = '<?xml version="1.0" encoding="UTF-8"?>\n'


def _png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (4, 4), (200, 200, 200)).save(buf, "PNG")
    return buf.getvalue()


def _gcode() -> bytes:
    return (
        "; HEADER_BLOCK_START\n"
        "; synthetic placeholder\n"
        "; estimated printing time (normal mode) = 1m 0s\n"
        "; filament used [mm] = 100.00\n"
        "; filament used [g] = 0.30\n"
        "; total filament used [g] = 0.30\n"
        "; HEADER_BLOCK_END\n"
        "\n"
        "G90\n"
        "G1 X10 Y10 F3000\n"
        "G1 X20 Y10 E1\n"
        "G1 X20 Y20 E1\n"
    ).encode()


def make_synthetic_template(path: Path, orca_version: str = "2.5.1") -> Path:
    """Write a placeholder package with the member names/order of a sliced Orca package."""
    settings = {
        "filament_colour": ["#FFFFFF"],
        "filament_type": ["PLA"],
        "nozzle_temperature": ["200"],
        "layer_height": "0.2",
        "flush_volumes_matrix": ["0"],
        "flush_volumes_vector": ["140", "140"],
        "different_settings_to_system": ["", "", ""],
        "filament_settings_id": ["synthetic filament"],
        "filament_self_index": ["1"],
        "filament_map": ["1"],
    }
    gcode = _gcode()
    slice_info = (
        _XML + "<config>\n"
        "  <header>\n"
        '    <header_item key="X-BBL-Client-Type" value="slicer"/>\n'
        '    <header_item key="X-BBL-Client-Version" value="01.00.00.00"/>\n'
        f'    <header_item key="OrcaSlicer-Version" value="{orca_version}"/>\n'
        "  </header>\n"
        "  <plate>\n"
        '    <metadata key="index" value="1"/>\n'
        '    <filament id="1" type="PLA" color="#FFFFFF" used_m="0.1" used_g="0.3"/>\n'
        "  </plate>\n"
        "</config>\n"
    )
    plate_json = {
        "bbox_all": [0.0, 0.0, 10.0, 10.0],
        "bbox_objects": [{"bbox": [0.0, 0.0, 10.0, 10.0], "id": 1, "name": "x"}],
        "filament_colors": ["#FFFFFF"],
        "filament_ids": [0],
    }
    png = _png()
    content = {
        "[Content_Types].xml": _XML + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>\n',
        "Metadata/plate_1.png": png,
        "Metadata/plate_1_small.png": png,
        "Metadata/plate_no_light_1.png": png,
        "Metadata/top_1.png": png,
        "Metadata/pick_1.png": png,
        "Metadata/plate_1.json": json.dumps(plate_json),
        "3D/3dmodel.model": _XML + "<model/>\n",
        "Metadata/project_settings.config": json.dumps(settings, indent=4),
        "Metadata/plate_1.gcode.md5": hashlib.md5(gcode).hexdigest().upper(),
        "Metadata/plate_1.gcode": gcode,
        "Metadata/_rels/model_settings.config.rels": _XML
        + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>\n',
        "Metadata/model_settings.config": _XML + "<config/>\n",
        "Metadata/slice_info.config": slice_info,
        "Metadata/filament_sequence.json": json.dumps({"plate_1": {"sequence": []}}),
        "_rels/.rels": _XML
        + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>\n',
    }
    assert list(content) == MEMBERS
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name in MEMBERS:
            z.writestr(name, content[name])
    return path
