"""Fill options: the same print sliced with less and less filament, so the user can choose.

Spec: docs/superpowers/specs/2026-12-10-fill-options-design.md. Below about the weight of the
skin (walls, top and bottom layers) only a change of shape saves more, so the options stop at a
light fill and a "hollow" one (lightning: posts only under the top surfaces).
"""

from __future__ import annotations

from pathlib import Path

from print3d import pipeline

# Only crosshatch with infill_combination=0 has printed on the AD5X; adaptive cubic with
# combination hung it (pipeline.HANG_RISKS). Lightning is irregular too: offer it only as
# untested until one test print passes, then set tested_on_printer to True here.
FILL_OPTIONS: dict[str, dict] = {
    "strong": {
        "label": "30% crosshatch (the template)",
        "set": {"sparse_infill_density": "30%", "sparse_infill_pattern": "crosshatch"},
        "strength": "solid feel; for parts that carry load or get dropped",
        "tested_on_printer": True,
    },
    "balanced": {
        "label": "10% crosshatch",
        "set": {"sparse_infill_density": "10%", "sparse_infill_pattern": "crosshatch"},
        "strength": "firm; for display parts that get handled",
        "tested_on_printer": True,
    },
    "light": {
        "label": "5% crosshatch",
        "set": {"sparse_infill_density": "5%", "sparse_infill_pattern": "crosshatch"},
        "strength": "light; walls carry it; for parts that only stand",
        "tested_on_printer": True,
    },
    "hollow": {
        "label": "hollow with posts (lightning 10%)",
        "set": {"sparse_infill_density": "10%", "sparse_infill_pattern": "lightning"},
        "strength": "lightest; walls only, posts hold up the top; a press on a wide face can dent it",
        "tested_on_printer": False,
    },
}
COMMON = {"infill_combination": "0"}
MIN_SAVING_G = 10.0
MIN_SAVING_SHARE = 0.10


def fill_options(
    parts, filaments, material: str, out: Path, bed_centre: tuple[float, float], title: str,
    overrides: dict[str, str], scale: tuple[float, float, float], slots: list[int] | None,
) -> dict:
    """Build every option into `<out dir>/fill/<key>/<out name>` and report grams and time."""
    out = Path(out)
    options = []
    for key, opt in FILL_OPTIONS.items():
        warnings: list[str] = []
        info = pipeline.build_all(
            parts, filaments, material, out.parent / "fill" / key / out.name, bed_centre, title,
            {**overrides, **COMMON, **opt["set"]}, warnings, scale, slots,
            discard_slicer_changes=True,  # these folders are ours; a re-run replaces them
        )
        options.append({
            "key": key, "label": opt["label"], "set": {**COMMON, **opt["set"]},
            "seconds": info["seconds"], "total_g": info["total_g"], "strength": opt["strength"],
            "tested_on_printer": opt["tested_on_printer"], "package": info["package"],
            "warnings": warnings,
        })
    return {"options": options, "worth_asking": _worth_asking(options)}


def _worth_asking(options: list[dict]) -> bool:
    """True when the lightest tested option saves at least 10 g and 10% on the strongest."""
    tested = [o["total_g"] for o in options if o["tested_on_printer"] and o["total_g"]]
    if len(tested) < 2:
        return False
    saving = max(tested) - min(tested)
    return saving >= MIN_SAVING_G and saving >= MIN_SAVING_SHARE * max(tested)
