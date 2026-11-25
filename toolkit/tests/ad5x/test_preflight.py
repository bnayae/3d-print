from print3d.ad5x.mapping import ToolMapping
from print3d.ad5x.preflight import preflight


def detail(status="ready", error="", slots=None):
    slots = slots if slots is not None else [
        {"slotId": 1, "hasFilament": True, "materialName": "PLA", "materialColor": "#161616"},
        {"slotId": 2, "hasFilament": True, "materialName": "PLA", "materialColor": "#067749"},
    ]
    return {"status": status, "errorCode": error, "matlStationInfo": {"slotInfos": slots}}


def entry(tools=2):
    return {
        "gcodeFileName": "benchy.3mf",
        "gcodeToolCnt": tools,
        "gcodeToolDatas": [
            {"toolId": 0, "materialColor": "#161616", "materialName": "PLA", "filamentWeight": 1.0, "slotId": 1},
            {"toolId": 1, "materialColor": "#067749", "materialName": "PLA", "filamentWeight": 1.0, "slotId": 2},
        ][:tools],
    }


MAPS = [
    ToolMapping(0, 1, "PLA", "#161616", "#161616"),
    ToolMapping(1, 2, "PLA", "#067749", "#067749"),
]


def check(report, name_part):
    return next(c for c in report.checks if name_part in c.name.lower())


def test_ready_and_all_slots_match():
    r = preflight(detail(), entry(), MAPS)
    assert r.ok
    assert r.needed_slots == [1, 2]
    assert r.needs_feed_test == r.needed_slots


def test_status_not_ready():
    r = preflight(detail(status="completed"), entry(), MAPS)
    c = check(r, "ready")
    assert not c.ok and not r.ok
    assert "clear" in c.fix.lower() and "plate" in c.fix.lower()


def test_error_code_present():
    r = preflight(detail(error="E0103"), entry(), MAPS)
    assert not check(r, "ready").ok and not r.ok
    assert "E0103" in check(r, "ready").detail


def test_tool_count_zero():
    r = preflight(detail(), entry(tools=0), [])
    c = check(r, "tool")
    assert not c.ok and not r.ok
    assert "3dp package" in c.fix


def test_slot_empty():
    s = [
        {"slotId": 1, "hasFilament": True, "materialName": "PLA", "materialColor": "#161616"},
        {"slotId": 2, "hasFilament": False, "materialName": "PLA", "materialColor": "#067749"},
    ]
    r = preflight(detail(slots=s), entry(), MAPS)
    assert not check(r, "slot 2").ok and not r.ok
    assert check(r, "slot 1").ok


def test_colour_mismatch():
    s = [
        {"slotId": 1, "hasFilament": True, "materialName": "PLA", "materialColor": "#161616"},
        {"slotId": 2, "hasFilament": True, "materialName": "PLA", "materialColor": "#FFFFFF"},
    ]
    r = preflight(detail(slots=s), entry(), MAPS)
    c = check(r, "slot 2")
    assert not c.ok and not r.ok
    assert c.fix == (
        "slot 2 has #FFFFFF PLA but tool 1 needs #067749 PLA — change the mapping or load that colour"
    )


def test_material_mismatch():
    s = [
        {"slotId": 1, "hasFilament": True, "materialName": "PLA", "materialColor": "#161616"},
        {"slotId": 2, "hasFilament": True, "materialName": "PETG", "materialColor": "#067749"},
    ]
    r = preflight(detail(slots=s), entry(), MAPS)
    c = check(r, "slot 2")
    assert not c.ok and not r.ok
    assert "PETG" in c.fix and "PLA" in c.fix and "tool 1" in c.fix


def test_slot_colour_field_does_not_hide_mismatch():
    """slot_colour is the slot's own colour; only tool_colour is the file's expectation."""
    s = [
        {"slotId": 1, "hasFilament": True, "materialName": "PLA", "materialColor": "#161616"},
        {"slotId": 2, "hasFilament": True, "materialName": "PLA", "materialColor": "#FFFFFF"},
    ]
    maps = [MAPS[0], ToolMapping(1, 2, "PLA", "#067749", "#FFFFFF")]
    assert not preflight(detail(slots=s), entry(), maps).ok


def test_colour_compare_ignores_leading_hash():
    s = [
        {"slotId": 1, "hasFilament": True, "materialName": "pla", "materialColor": "161616"},
        {"slotId": 2, "hasFilament": True, "materialName": "PLA", "materialColor": "#067749"},
    ]
    assert preflight(detail(slots=s), entry(), MAPS).ok


def test_colour_compare_is_case_insensitive():
    s = [
        {"slotId": 1, "hasFilament": True, "materialName": "PLA", "materialColor": "#161616"},
        {"slotId": 2, "hasFilament": True, "materialName": "PLA", "materialColor": "#067749".lower()},
    ]
    assert preflight(detail(slots=s), entry(), MAPS).ok


def test_unknown_slot_fails():
    r = preflight(detail(slots=[]), entry(), MAPS)
    assert not r.ok


def test_table_has_one_row_per_check():
    r = preflight(detail(status="completed"), entry(), MAPS)
    lines = r.table().splitlines()
    assert lines[0].startswith("| Check | Result | Detail | Fix |")
    assert len(lines) == 2 + len(r.checks)
    assert "❌" in r.table() and "✅" in r.table()


def entry_n(n):
    return {
        "gcodeToolCnt": n,
        "gcodeToolDatas": [
            {"toolId": i, "materialColor": "#161616", "materialName": "PLA", "filamentWeight": 1.0, "slotId": 1}
            for i in range(n)
        ],
    }


def _mapped_fail(r):
    c = check(r, "every tool mapped")
    assert not c.ok and not r.ok
    return c


def test_four_tools_three_mappings_fails():
    maps = [ToolMapping(i, 1, "PLA", "#161616", "#161616") for i in range(3)]
    c = _mapped_fail(preflight(detail(), entry_n(4), maps))
    assert "missing tools [3]" in c.fix


def test_tool_without_mapping_fails():
    maps = [MAPS[0], ToolMapping(2, 2, "PLA", "#067749", "#067749")]
    e = entry()
    e["gcodeToolDatas"][1]["toolId"] = 1
    e["gcodeToolDatas"].append({"toolId": 2})
    e["gcodeToolCnt"] = 3
    c = _mapped_fail(preflight(detail(), e, maps))
    assert "missing tools [1]" in c.fix


def test_mapping_for_unknown_tool_fails():
    maps = MAPS + [ToolMapping(2, 1, "PLA", "#161616", "#161616")]
    c = _mapped_fail(preflight(detail(), entry(), maps))
    assert "unknown tools [2]" in c.fix


def test_duplicate_tool_ids_fail():
    maps = [MAPS[0], ToolMapping(0, 2, "PLA", "#067749", "#067749")]
    c = _mapped_fail(preflight(detail(), entry(), maps))
    assert "duplicate" in c.fix


def test_out_of_range_ids_fail():
    maps = [ToolMapping(0, 1, "PLA", "#161616", "#161616"), ToolMapping(1, 5, "PLA", "#067749", "#067749")]
    c = _mapped_fail(preflight(detail(), entry(), maps))
    assert "slot ids out of range" in c.fix
    maps = [ToolMapping(0, 1, "PLA", "#161616", "#161616"), ToolMapping(7, 2, "PLA", "#067749", "#067749")]
    c = _mapped_fail(preflight(detail(), entry(), maps))
    assert "out of range" in c.fix


def test_single_tool_with_no_mapping_fails():
    _mapped_fail(preflight(detail(), entry_n(1), []))


def test_single_colour_with_one_mapping_passes():
    r = preflight(detail(), entry_n(1), [MAPS[0]])
    assert r.ok
    assert r.needed_slots == [1] and r.needs_feed_test == [1]


def test_tool_ids_fall_back_to_count_when_no_tool_datas():
    e = {"gcodeToolCnt": 2}
    assert preflight(detail(), e, MAPS).ok
    assert not preflight(detail(), e, [MAPS[0]]).ok
