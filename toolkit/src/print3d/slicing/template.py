"""Per-material template packages: the user's own OrcaSlicer GUI export, kept once per material."""

from __future__ import annotations

import json
import re
import shutil
import zipfile
from dataclasses import dataclass
from pathlib import Path

from print3d.config import home
from print3d.errors import BadInput, EnvironmentProblem

REQUIRED_MEMBERS = (
    "Metadata/plate_1.gcode",
    "Metadata/plate_1.json",
    "Metadata/project_settings.config",
    "Metadata/slice_info.config",
)

_HOW_TO = (
    "Slice any small single-colour model in OrcaSlicer with the AD5X 0.4 profile, then "
    "File -> Export -> Export plate sliced file (.gcode.3mf)."
)
_MATERIAL_RE = re.compile(r"[A-Z0-9][A-Z0-9_+-]*")
_VERSION_RE = re.compile(r'key="OrcaSlicer-Version"\s+value="([^"]*)"')


@dataclass
class Template:
    material: str
    package_path: Path
    settings: dict
    file_order: list[str]
    orca_version: str


def _normalize(material: str) -> str:
    material = material.upper()
    if not _MATERIAL_RE.fullmatch(material):
        raise BadInput(
            f"Invalid material name {material!r}",
            hint="Use letters, digits, '_', '+' or '-', e.g. PLA, PETG, PLA-CF.",
        )
    return material


def _template_dir(material: str) -> Path:
    return home() / "templates" / material


def _read(package: Path, material: str) -> Template:
    try:
        with zipfile.ZipFile(package) as z:
            names = z.namelist()
            missing = [m for m in REQUIRED_MEMBERS if m not in names]
            if missing:
                raise BadInput(
                    f"{package.name} is not an OrcaSlicer sliced package (missing {', '.join(missing)})",
                    hint=_HOW_TO,
                )
            settings = json.loads(z.read("Metadata/project_settings.config"))
            slice_info = z.read("Metadata/slice_info.config").decode("utf-8", "replace")
    except (zipfile.BadZipFile, json.JSONDecodeError) as e:
        raise BadInput(f"{package.name} is not a valid OrcaSlicer sliced package: {e}", hint=_HOW_TO) from e
    m = _VERSION_RE.search(slice_info)
    return Template(material, package, settings, names, m.group(1) if m else "")


def setup_template(gui_package: Path, material: str) -> Template:
    material = _normalize(material)
    gui_package = Path(gui_package)
    if not gui_package.is_file():
        raise BadInput(f"No such file: {gui_package}", hint=_HOW_TO)
    parsed = _read(gui_package, material)
    dest_dir = _template_dir(material)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / "template.gcode.3mf"
    shutil.copyfile(gui_package, dest)
    (dest_dir / "project_settings.json").write_text(json.dumps(parsed.settings, indent=2))
    parsed.package_path = dest
    return parsed


def load_template(material: str = "PLA") -> Template:
    material = _normalize(material)
    package = _template_dir(material) / "template.gcode.3mf"
    if not package.is_file():
        raise EnvironmentProblem(
            f"No {material} template set up",
            hint=f"Run: 3dp setup --from <your-orca-export.gcode.3mf> --material {material}. {_HOW_TO}",
        )
    return _read(package, material)
