"""Build an OrcaSlicer project 3MF (one object, one part per colour) from STL parts.

OrcaSlicer's CLI cannot resolve the AD5X system presets, but it slices a project 3MF that
carries a flattened Metadata/project_settings.config. That config comes from the user's own
single-filament template and is widened here to one entry per filament.

STL input: binary STL only (ASCII STL is rejected with BadInput; re-export as binary).
"""

from __future__ import annotations

import copy
import json
import struct
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

import numpy as np
import trimesh

from print3d.errors import BadInput
from print3d.slicing.template import Template

BUILD_VOLUME = 220.0


@dataclass
class Part:
    stl: Path
    name: str
    filament: int  # 1-based; equals the IFS slot by default


@dataclass
class Filament:
    colour: str
    material: str = "PLA"


# Per-filament keys in Orca's project config that are not named filament_*.
FILAMENT_KEYS: frozenset[str] = frozenset({
    "activate_air_filtration", "activate_chamber_temp_control", "additional_cooling_fan_speed",
    "chamber_temperature", "close_fan_the_first_x_layers", "complete_print_exhaust_fan_speed",
    "cool_plate_temp", "cool_plate_temp_initial_layer", "default_filament_colour",
    "dont_slow_down_outer_wall", "during_print_exhaust_fan_speed", "enable_overhang_bridge_fan",
    "enable_pressure_advance", "eng_plate_temp", "eng_plate_temp_initial_layer",
    "fan_cooling_layer_time", "fan_max_speed", "fan_min_speed", "full_fan_speed_layer",
    "hot_plate_temp", "hot_plate_temp_initial_layer", "idle_temperature",
    "internal_bridge_fan_speed", "ironing_fan_speed", "nozzle_temperature",
    "nozzle_temperature_initial_layer", "nozzle_temperature_range_high",
    "nozzle_temperature_range_low", "overhang_fan_speed", "overhang_fan_threshold",
    "pressure_advance", "adaptive_pressure_advance", "adaptive_pressure_advance_bridges",
    "adaptive_pressure_advance_model", "adaptive_pressure_advance_overhangs",
    "reduce_fan_stop_start_freq", "required_nozzle_HRC", "slow_down_for_layer_cooling",
    "slow_down_layer_time", "slow_down_min_speed", "supertack_plate_temp",
    "supertack_plate_temp_initial_layer", "support_material_interface_fan_speed",
    "temperature_vitrification", "textured_cool_plate_temp",
    "textured_cool_plate_temp_initial_layer", "textured_plate_temp",
    "textured_plate_temp_initial_layer", "first_x_layer_fan_speed", "chamber_minimal_temperature",
    "activate_air_filtration_during_print", "activate_air_filtration_on_completion",
    "additional_fan_full_speed_layer", "close_additional_fan_first_x_layers",
    "long_retractions_when_cut", "retraction_distances_when_cut", "initial_layer_fan_speed",
    "long_retractions_when_ec", "retraction_distances_when_ec",
})
NOT_PER_FILAMENT = frozenset({"filament_map_2"})


def _is_filament_key(key: str) -> bool:
    return key not in NOT_PER_FILAMENT and (key.startswith("filament_") or key in FILAMENT_KEYS)


def _name_in_diff(diff: list[str], index: int, key: str) -> None:
    names = [x for x in diff[index].split(";") if x]
    if key not in names:
        diff[index] = ";".join(names + [key])


def _binary_stl(data: bytes) -> np.ndarray | None:
    n = struct.unpack_from("<I", data, 80)[0] if len(data) >= 84 else -1
    if n <= 0 or len(data) != 84 + 50 * n:
        return None
    rec = np.frombuffer(data, dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")], count=n, offset=84)
    return rec["v"].reshape(-1, 3).astype(np.float64)


def read_stl(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """STL (binary, or ASCII via trimesh) -> (unique vertices, triangle indices)."""
    name = Path(path).name
    try:
        data = Path(path).read_bytes()
    except OSError as e:
        raise BadInput(f"Cannot read STL {path}: {e}") from e
    tri = _binary_stl(data)
    if tri is None:
        try:
            mesh = trimesh.load(str(path), file_type="stl", force="mesh")
            verts, faces = np.asarray(mesh.vertices, dtype=np.float64), np.asarray(mesh.faces)
        except Exception as e:
            raise BadInput(
                f"{name} is not a readable STL file", hint="Re-export the part as an STL."
            ) from e
        if len(faces) == 0:
            raise BadInput(f"{name} contains no triangles")
        tri = verts[faces].reshape(-1, 3)
    verts, idx = np.unique(np.round(tri, 5), axis=0, return_inverse=True)
    return verts, idx.reshape(-1, 3)


def parts_extent(parts: list[Part]) -> np.ndarray:
    """Overall X, Y, Z size in mm of all parts together, unscaled."""
    allv = np.vstack([read_stl(p.stl)[0] for p in parts])
    return allv.max(0) - allv.min(0)


def mesh_xml(oid: int, v: np.ndarray, f: np.ndarray) -> str:
    vs = "".join(f'<vertex x="{a:.5f}" y="{b:.5f}" z="{c:.5f}"/>' for a, b, c in v)
    ts = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in f)
    return f'<object id="{oid}" type="model"><mesh><vertices>{vs}</vertices><triangles>{ts}</triangles></mesh></object>'


def _luminance(colour: str) -> float:
    h = colour.strip().lstrip("#")
    try:
        r, g, b = (int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError as e:
        raise BadInput(f"Invalid colour {colour!r}", hint="Use #RRGGBB.") from e
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def default_flush(colours: list[str]) -> list[list[int]]:
    """Purge volume (mm3) from row colour to column colour, before flush_multiplier.

    Diagonal 0; anything into a dark colour is low (120); otherwise dark into light is the
    highest (up to 700) and light into slightly darker/equal is low.
    """
    lum = [_luminance(c) for c in colours]
    n = len(colours)
    m = [[0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            if lum[j] < 0.1 or lum[j] <= lum[i]:
                m[i][j] = 120
            else:
                m[i][j] = round(250 + 450 * (lum[j] - lum[i]))
    return m


def widen_settings(
    settings: dict,
    filaments: list[Filament],
    flush: list[list[int]] | None,
    overrides: dict[str, str] | None = None,
    warnings_out: list[str] | None = None,
) -> dict:
    """Widen a single-filament project config to len(filaments) filaments (input is not mutated)."""
    cfg = copy.deepcopy(settings)
    n = len(filaments)
    if n < 1:
        raise BadInput("At least one filament is required")
    for k, v in cfg.items():
        if isinstance(v, list) and len(v) == 1 and _is_filament_key(k):
            cfg[k] = v * n
    cfg["filament_colour"] = [f.colour for f in filaments]
    if "filament_type" in cfg:
        cfg["filament_type"] = [f.material for f in filaments]
    cfg["filament_self_index"] = [str(i + 1) for i in range(n)]
    cfg["filament_map"] = ["1"] * n
    flush = flush if flush is not None else default_flush([f.colour for f in filaments])
    if len(flush) != n or any(len(r) != n for r in flush):
        raise BadInput(f"flush matrix must be {n}x{n}")
    cfg["flush_volumes_matrix"] = [str(x) for row in flush for x in row]
    cfg["flush_volumes_vector"] = ["140"] * (2 * n)
    # OrcaSlicer's CLI reloads the system presets and keeps a project value only when this list
    # names its key, in the entry of its preset: [process, filament 1..n, printer]. A key named
    # in the wrong entry is silently sliced at the preset value.
    diff = cfg.get("different_settings_to_system")
    if diff:
        # Every filament is widened from filament 1, so it carries filament 1's names too.
        filament = diff[1] if len(diff) > 2 else ""
        printer = diff[-1] if len(diff) > 1 else ""
        diff = cfg["different_settings_to_system"] = [diff[0]] + [filament] * n + [printer]
    for k, v in (overrides or {}).items():
        if k in cfg:
            cfg[k] = [v] * len(cfg[k]) if isinstance(cfg[k], list) else v
            if diff:
                # Process and printer keys can't be told apart by name; naming a key in both
                # entries keeps it (checked with Orca 2.5.3) and the other entry ignores it.
                # A filament key must not be named there: Orca then drops it, or with it in a
                # filament entry too, fails to slice. pipeline.unapplied_overrides catches misses.
                for i in (range(1, n + 1) if _is_filament_key(k) else (0, n + 1)):
                    _name_in_diff(diff, i, k)
        elif warnings_out is not None:
            warnings_out.append(f"Unknown setting {k!r} ignored (not in the template)")
    return cfg


def _first_float(value, default: float | None = None) -> float | None:
    if isinstance(value, list):
        value = value[0] if value else None
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _prime_tower_warning(settings: dict, n_filaments: int, footprint: tuple[float, float, float, float]) -> str | None:
    """Plain-language warning if the parts' XY footprint overlaps the prime tower (assumed square)."""
    if n_filaments < 2:
        return None
    tx = _first_float(settings.get("wipe_tower_x"))
    ty = _first_float(settings.get("wipe_tower_y"))
    if tx is None or ty is None:
        return None
    w = _first_float(settings.get("prime_tower_width"), 35.0)
    x0, y0, x1, y1 = footprint
    if x0 < tx + w and x1 > tx and y0 < ty + w and y1 > ty:
        return (
            f"Parts overlap the prime tower at ({tx:g}, {ty:g}); "
            "move them with a different bed centre (e.g. --bed-centre 100,100)"
        )
    return None


_NS = (
    'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
    'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
    'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p"'
)
_TYPES = (
    '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
    '<Default Extension="png" ContentType="image/png"/><Default Extension="gcode" ContentType="text/x.gcode"/></Types>'
)


def _rel(target: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Target="{target}" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'
    )


def build_project(
    parts: list[Part],
    filaments: list[Filament],
    template: Template,
    out: Path,
    bed_centre: tuple[float, float] = (110.0, 110.0),
    title: str = "",
    flush: list[list[int]] | None = None,
    overrides: dict[str, str] | None = None,
    warnings_out: list[str] | None = None,
    scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> Path:
    if not parts:
        raise BadInput("No parts given")
    for p in parts:
        if not 1 <= p.filament <= len(filaments):
            raise BadInput(
                f"Part {p.name!r} uses filament {p.filament}, but only {len(filaments)} filament(s) are defined",
                hint=f"Use a filament number from 1 to {len(filaments)}.",
            )
    factor = np.asarray(scale, dtype=np.float64)
    meshes = [(v * factor, f) for v, f in (read_stl(p.stl) for p in parts)]
    allv = np.vstack([v for v, _ in meshes])
    lo, hi = allv.min(0), allv.max(0)
    size = hi - lo
    if (size > BUILD_VOLUME).any():
        raise BadInput(
            f"Parts are {size[0]:.1f} x {size[1]:.1f} x {size[2]:.1f} mm, larger than the {BUILD_VOLUME:.0f} mm build volume",
            hint="Scale it down (--scale) or use --fit bed for the largest size that fits.",
        )
    settings = widen_settings(template.settings, filaments, flush, overrides, warnings_out)
    centre = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])

    objs, comps, parts_cfg = [], [], []
    for pid, ((v, f), part) in enumerate(zip(meshes, parts), start=1):
        objs.append(mesh_xml(pid, v - centre, f))
        comps.append(
            f'<component p:path="/3D/Objects/object_1.model" objectid="{pid}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>'
        )
        parts_cfg.append(
            f'<part id="{pid}" subtype="normal_part"><metadata key="name" value={quoteattr(part.name)}/>'
            f'<metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>'
            f'<metadata key="extruder" value="{part.filament}"/></part>'
        )

    sub = (
        f'<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xml:lang="en-US" {_NS}>'
        f'<metadata name="BambuStudio:3mfVersion">1</metadata><resources>{"".join(objs)}</resources><build/></model>'
    )
    tx, ty = float(bed_centre[0]), float(bed_centre[1])
    if warnings_out is not None:
        footprint = (tx - size[0] / 2, ty - size[1] / 2, tx + size[0] / 2, ty + size[1] / 2)
        msg = _prime_tower_warning(settings, len(filaments), footprint)
        if msg:
            warnings_out.append(msg)
    root = (
        f'<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xml:lang="en-US" {_NS}>'
        f'<metadata name="Application">OrcaSlicer-{escape(template.orca_version)}</metadata>'
        '<metadata name="BambuStudio:3mfVersion">1</metadata>'
        f'<metadata name="Title">{escape(title)}</metadata>'
        f'<resources><object id="10" type="model"><components>{"".join(comps)}</components></object></resources>'
        f'<build><item objectid="10" transform="1 0 0 0 1 0 0 0 1 {tx} {ty} 0" printable="1"/></build></model>'
    )
    model_cfg = (
        '<?xml version="1.0" encoding="UTF-8"?><config><object id="10">'
        f'<metadata key="name" value={quoteattr(title or "plate")}/><metadata key="extruder" value="1"/>'
        f'{"".join(parts_cfg)}</object>'
        '<plate><metadata key="plater_id" value="1"/><metadata key="plater_name" value=""/>'
        '<metadata key="locked" value="false"/><metadata key="filament_map_mode" value="Auto For Flush"/>'
        f'<metadata key="filament_maps" value="{" ".join(["1"] * len(filaments))}"/>'
        '<model_instance><metadata key="object_id" value="10"/><metadata key="instance_id" value="0"/>'
        '<metadata key="identify_id" value="100"/></model_instance></plate>'
        f'<assemble><assemble_item object_id="10" instance_id="0" transform="1 0 0 0 1 0 0 0 1 {tx} {ty} 0" offset="0 0 0"/></assemble>'
        "</config>"
    )

    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", _TYPES)
        z.writestr("_rels/.rels", _rel("/3D/3dmodel.model"))
        z.writestr("3D/3dmodel.model", root)
        z.writestr("3D/_rels/3dmodel.model.rels", _rel("/3D/Objects/object_1.model"))
        z.writestr("3D/Objects/object_1.model", sub)
        z.writestr("Metadata/model_settings.config", model_cfg)
        z.writestr("Metadata/project_settings.config", json.dumps(settings, indent=4))
    return out
