"""Orchestration behind the `3dp` CLI: project 3MF + metadata, slice, package, build."""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path

from print3d.errors import BadInput
from print3d.slicing import orca
from print3d.slicing.package import package_gcode
from print3d.slicing.project3mf import BUILD_VOLUME, Filament, Part, build_project, parts_extent
from print3d.slicing.template import load_template

META_NAME = "Metadata/print3d.json"
_COLOUR_RE = re.compile(r"#[0-9A-Fa-f]{6}")


def parse_part(spec: str) -> Part:
    """`<stl>:<name>:<filament>`; the path may itself contain ':'."""
    bits = spec.rsplit(":", 2)
    if len(bits) != 3 or not bits[0] or not bits[1]:
        raise BadInput(f"Bad --part {spec!r}", hint="Use --part <stl>:<name>:<filament>, e.g. --part body.stl:Body:1")
    stl, name, fil = bits
    try:
        n = int(fil)
    except ValueError:
        raise BadInput(f"Bad --part {spec!r}: filament {fil!r} is not a number",
                       hint="Use --part <stl>:<name>:<filament>, e.g. --part body.stl:Body:1") from None
    path = Path(stl).expanduser()
    if not path.is_file():
        raise BadInput(f"No such STL: {path}", hint="Check the path in --part.")
    return Part(path.resolve(), name, n)


def parse_bed_centre(text: str) -> tuple[float, float]:
    try:
        x, y = (float(v) for v in text.split(","))
    except ValueError:
        raise BadInput(f"Bad --bed-centre {text!r}", hint="Use --bed-centre X,Y in mm, e.g. 110,110") from None
    return (x, y)


def parse_overrides(items: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for item in items:
        key, sep, value = item.partition("=")
        if not sep or not key:
            raise BadInput(f"Bad --set {item!r}", hint="Use --set key=value, e.g. --set layer_height=0.12")
        out[key] = value
    return out


def _same_value(a: str, b: str) -> bool:
    try:
        return abs(float(a) - float(b)) < 1e-6  # Orca writes 150 as 150.000
    except ValueError:
        return a.strip() == b.strip()


def unapplied_overrides(gcode: str, overrides: dict[str, str]) -> list[str]:
    """--set values that OrcaSlicer did not slice with, read from the settings the G-code echoes.

    Orca keeps a project value only when the project's diff list names it in the right entry;
    otherwise it slices at the system preset value without a word. A key the G-code does not echo
    can't be checked and is skipped.
    """
    msgs = []
    for key, want in overrides.items():
        found = re.findall(rf"^; {re.escape(key)} = (.*)$", gcode, re.M)
        if not found:
            continue
        got = found[-1].strip()
        if not (_same_value(got, want) or all(_same_value(g, want) for g in got.split(","))):
            msgs.append(f"Setting {key}={want} did not reach the G-code: OrcaSlicer sliced with {got}")
    return msgs


# Settings in a sliced file that hung the AD5X (fw 3.1.8) on "uploading file" after the start
# until a power cycle. 2026-12-07, the winterland landscape plate: with both on it hung in 5 of 6
# starts, whatever the file name, leveling or upload path (upload then start, or one request);
# re-sliced with crosshatch and no combination it printed at once. Every file that ever printed
# had crosshatch infill and infill_combination 0. Which of the two is to blame is not known.
HANG_RISKS = {
    "sparse_infill_pattern": ("adaptivecubic", "crosshatch"),
    "infill_combination": ("1", "0"),
}


def hang_risks(gcode: str) -> list[str]:
    """Warnings for settings in the sliced G-code that are known to hang the printer."""
    msgs = []
    for key, (bad, good) in HANG_RISKS.items():
        found = re.findall(rf"^; {re.escape(key)} = (.*)$", gcode, re.M)
        if found and found[-1].strip() == bad:
            msgs.append(
                f"Setting {key}={bad} hung the AD5X on 'uploading file' in 5 of 6 starts (2026-12-07): "
                f"don't print this file; build again with --set {key}={good} (the template's value)"
            )
    return msgs


FIT_MARGIN = 5.0  # mm kept free on each side of the bed by --fit bed
_SCALE_HINT = "Use --scale 0.8, --scale 80% or --scale X,Y,Z (e.g. 1,1,0.5), or --fit bed."


def parse_scale(text: str | None) -> tuple[float, float, float]:
    """'0.8', '80%' or 'X,Y,Z' (each may be a percentage) -> per-axis factors."""
    if not text:
        return (1.0, 1.0, 1.0)
    items = [t.strip() for t in text.split(",")]
    try:
        vals = [float(t[:-1]) / 100 if t.endswith("%") else float(t) for t in items]
    except ValueError:
        raise BadInput(f"Bad --scale {text!r}", hint=_SCALE_HINT) from None
    if len(vals) not in (1, 3) or not all(0 < v < 100 for v in vals):
        raise BadInput(f"Bad --scale {text!r}", hint=_SCALE_HINT)
    return (vals[0],) * 3 if len(vals) == 1 else tuple(vals)


def fit_bed_scale(parts: list[Part]) -> float:
    """Largest uniform factor that fits the bed with FIT_MARGIN on each side."""
    x, y, z = parts_extent(parts)
    room = BUILD_VOLUME - 2 * FIT_MARGIN
    return float(min(room / x, room / y, BUILD_VOLUME / z))


def resolve_scale(parts: list[Part], scale: str | None, fit: str | None) -> tuple[float, float, float]:
    if fit and scale:
        raise BadInput("Use either --scale or --fit, not both", hint=_SCALE_HINT)
    if fit:
        if fit != "bed":
            raise BadInput(f"Unknown --fit {fit!r}", hint="The only fit is --fit bed.")
        return (fit_bed_scale(parts),) * 3
    return parse_scale(scale)


def make_filaments(colours: list[str], material: str) -> list[Filament]:
    if not colours:
        raise BadInput("No --colour given", hint="Give one --colour #RRGGBB per filament, in order.")
    for c in colours:
        if not _COLOUR_RE.fullmatch(c):
            raise BadInput(f"Bad --colour {c!r}", hint="Use #RRGGBB, e.g. --colour #FF0000")
    material = material.upper()
    return [Filament(c, material) for c in colours]


def create_project(
    parts: list[Part], filaments: list[Filament], material: str, out: Path,
    bed_centre: tuple[float, float], title: str, overrides: dict[str, str], warnings: list[str],
    scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> Path:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    template = load_template(material)
    build_project(parts, filaments, template, out, bed_centre=bed_centre, title=title,
                  overrides=overrides or None, warnings_out=warnings, scale=scale)
    meta = {
        "parts": [{"stl": str(p.stl), "name": p.name, "filament": p.filament} for p in parts],
        "filaments": [{"colour": f.colour, "material": f.material} for f in filaments],
        "material": material.upper(),
        "bed_centre": list(bed_centre),
        "title": title,
        "scale": scale[0] if len(set(scale)) == 1 else list(scale),
    }
    text = json.dumps(meta, ensure_ascii=False, indent=2)
    with zipfile.ZipFile(out, "a") as z:
        z.writestr(META_NAME, text)
    # OrcaSlicer drops files it doesn't know when it saves a project, so keep a copy beside it.
    meta_sidecar(out).write_text(text, encoding="utf-8")
    return out


def meta_sidecar(project: Path) -> Path:
    """`model.3mf` -> `model.print3d.json`: the build details, kept outside the project file."""
    return Path(project).with_suffix(".print3d.json")


def read_meta(project: Path) -> dict:
    try:
        with zipfile.ZipFile(project) as z:
            return json.loads(z.read(META_NAME))
    except KeyError:
        pass  # saved by OrcaSlicer: read the copy beside the project
    except (OSError, zipfile.BadZipFile, json.JSONDecodeError) as e:
        raise BadInput(
            f"{Path(project).name} has no usable {META_NAME} ({e.__class__.__name__})",
            hint="Only projects made by `3dp project` or `3dp build` can be packaged.",
        ) from e
    try:
        return json.loads(meta_sidecar(project).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise BadInput(
            f"{Path(project).name} has no usable {META_NAME} ({e.__class__.__name__})",
            hint="Only projects made by `3dp project` or `3dp build` can be packaged.",
        ) from e


def slice_stage(project: Path, outdir: Path) -> orca.SliceResult:
    if not Path(project).is_file():
        raise BadInput(f"No such project: {project}", hint="Create one with `3dp project`.")
    return orca.slice_project(Path(project), Path(outdir))


def package_stage(gcode: Path, project: Path, out: Path) -> Path:
    meta = read_meta(project)
    if not Path(gcode).is_file():
        raise BadInput(f"No such G-code file: {gcode}")
    parts = []
    for p in meta["parts"]:
        if not Path(p["stl"]).is_file():
            raise BadInput(f"Part STL no longer exists: {p['stl']}", hint="Restore the file or rebuild the project.")
        parts.append(Part(Path(p["stl"]), p["name"], p["filament"]))
    filaments = [Filament(f["colour"], f["material"]) for f in meta["filaments"]]
    template = load_template(meta["material"])
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    name = meta.get("title") or Path(project).stem
    package_gcode(Path(gcode), parts, filaments, template, out, name, bed_centre=tuple(meta["bed_centre"]))
    return out


def build_all(
    parts: list[Part], filaments: list[Filament], material: str, project: Path,
    bed_centre: tuple[float, float], title: str, overrides: dict[str, str], warnings: list[str],
    scale: tuple[float, float, float] = (1.0, 1.0, 1.0), slots: list[int] | None = None,
    discard_slicer_changes: bool = False,
) -> dict:
    project = Path(project)
    package = project.with_name(project.name.removesuffix(".3mf") + ".gcode.3mf")
    if not discard_slicer_changes and changed_in_slicer(project):
        raise BadInput(
            f"{project.name} was changed in OrcaSlicer after the last build; building again would overwrite those changes",
            hint=f"Use them: `3dp reslice \"{project}\"`. Or start again from the STL files with --discard-slicer-changes.",
        )
    # A failed build must not leave a previous run's results looking valid.
    (project.parent / "build.json").unlink(missing_ok=True)
    package.unlink(missing_ok=True)
    create_project(parts, filaments, material, project, bed_centre, title, overrides, warnings, scale)
    res = slice_stage(project, project.parent / "slice")
    gcode = Path(res.gcode).read_text(encoding="utf-8", errors="replace")
    if overrides:
        warnings.extend(unapplied_overrides(gcode, overrides))
    warnings.extend(hang_risks(gcode))
    package_stage(res.gcode, project, package)
    info = {
        "seconds": res.seconds,
        "total_g": res.total_g,
        "used_g": res.used_g,
        "tool_count": len(filaments),
        "scale": scale[0] if len(set(scale)) == 1 else list(scale),
        "colours": [f.colour.upper() for f in filaments],
        "mapping": [{"tool": i, "slot": s} for i, s in enumerate(slots or range(1, len(filaments) + 1))],
        "package": str(package),
        "project": str(project),
    }
    (project.parent / "build.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    return info


def parse_slots(text: str | None, filaments: int) -> list[int] | None:
    """`--slots 1,3`: the IFS slot (1-4) of each filament, in order; one per filament."""
    if text is None:
        return None
    try:
        slots = [int(x) for x in text.split(",")]
    except ValueError:
        raise BadInput(f"Bad --slots {text!r}", hint="Use slot numbers 1-4, comma separated, e.g. --slots 1,3.")
    if len(slots) != filaments or not all(1 <= s <= 4 for s in slots):
        raise BadInput(f"--slots needs one slot (1-4) per filament: got {text!r} for {filaments} filament(s)",
                       hint="Give one slot per --colour, in order.")
    return slots


def changed_in_slicer(project: Path) -> bool:
    """True when the project was saved (in OrcaSlicer) after the build that made it."""
    project, info = Path(project), Path(project).parent / "build.json"
    try:
        return project.stat().st_mtime > info.stat().st_mtime + 1
    except OSError:
        return False


def reslice(project: Path, warnings: list[str] | None = None) -> dict:
    """Slice a project as it was last saved (OrcaSlicer changes included) and package it again.
    Keeps the slot mapping and colours of the previous build; times and grams come from this slice."""
    project = Path(project)
    meta = read_meta(project)
    info_path = project.parent / "build.json"
    try:
        prev = json.loads(info_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        prev = {}
    package = project.with_name(project.name.removesuffix(".3mf") + ".gcode.3mf")
    res = slice_stage(project, project.parent / "slice")
    if warnings is not None:
        warnings.extend(hang_risks(Path(res.gcode).read_text(encoding="utf-8", errors="replace")))
    package_stage(res.gcode, project, package)
    n = len(meta["filaments"])
    info = {
        "seconds": res.seconds,
        "total_g": res.total_g,
        "used_g": res.used_g,
        "tool_count": n,
        "scale": meta.get("scale", prev.get("scale", 1.0)),
        "colours": [f["colour"].upper() for f in meta["filaments"]],
        "mapping": prev.get("mapping") or [{"tool": i, "slot": i + 1} for i in range(n)],
        "package": str(package),
        "project": str(project),
        "resliced_from_slicer": True,
    }
    info_path.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    return info
