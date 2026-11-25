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
    assert "set_slot" in c.fix and "mapping" in c.fix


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
