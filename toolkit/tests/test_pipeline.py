from print3d.pipeline import unapplied_overrides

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
