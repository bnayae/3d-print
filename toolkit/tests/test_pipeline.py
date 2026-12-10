from print3d.pipeline import hang_risks, unapplied_overrides

GCODE = """; HEADER_BLOCK_START
; total layer number: 82
; HEADER_BLOCK_END
G1 Z.25
; CONFIG_BLOCK_START
; layer_height = 0.2
; nozzle_temperature = 225,225
; sparse_infill_density = 30%
; wipe_tower_x = 150.000
; seam_position = aligned
; CONFIG_BLOCK_END
"""


def test_applied_overrides_pass_in_orcas_own_formatting():
    assert unapplied_overrides(GCODE, {
        "nozzle_temperature": "225", "sparse_infill_density": "30%", "wipe_tower_x": "150",
        "seam_position": "aligned",
    }) == []


def test_an_override_orca_dropped_is_reported_with_the_value_it_used():
    (msg,) = unapplied_overrides(GCODE, {"layer_height": "0.12"})
    assert "layer_height=0.12" in msg and "0.2" in msg


def test_an_override_on_one_filament_only_is_reported():
    assert len(unapplied_overrides(GCODE, {"nozzle_temperature": "230"})) == 1
    assert len(unapplied_overrides("; nozzle_temperature = 225,230\n", {"nozzle_temperature": "225"})) == 1


def test_a_setting_missing_from_the_gcode_is_not_reported():
    assert unapplied_overrides(GCODE, {"not_echoed": "1"}) == []


# 2026-12-07: the landscape plate (adaptive cubic 10% + infill_combination) hung the AD5X on
# "uploading file" in 5 of 6 starts, whatever the name, leveling or upload path; re-sliced with
# crosshatch and no combination it printed. Every file that printed had both settings off.
def test_template_infill_has_no_hang_risk():
    assert hang_risks(GCODE + "; sparse_infill_pattern = crosshatch\n; infill_combination = 0\n") == []


def test_adaptive_cubic_infill_is_a_hang_risk():
    (msg,) = hang_risks(GCODE + "; sparse_infill_pattern = adaptivecubic\n")
    assert "sparse_infill_pattern=adaptivecubic" in msg and "crosshatch" in msg and "uploading file" in msg


def test_infill_combination_is_a_hang_risk():
    (msg,) = hang_risks(GCODE + "; infill_combination = 1\n")
    assert "infill_combination=1" in msg


def test_both_risks_are_reported():
    assert len(hang_risks("; sparse_infill_pattern = adaptivecubic\n; infill_combination = 1\n")) == 2
