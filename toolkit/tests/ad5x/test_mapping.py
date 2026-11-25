import base64
import json

import pytest

from print3d.ad5x.mapping import ToolMapping, mappings_header, mappings_json, validate_mappings
from print3d.errors import BadInput


def four():
    return [ToolMapping(i, i + 1, "PLA", "#FF0000", "#00FF00") for i in range(4)]


def test_validate_accepts_good_mappings():
    validate_mappings(four(), tool_count=4)


def test_validate_rejects_count_mismatch():
    with pytest.raises(BadInput):
        validate_mappings(four()[:3], tool_count=4)


@pytest.mark.parametrize("slot", [0, 5])
def test_validate_rejects_bad_slot(slot):
    m = four()
    m[1].slot_id = slot
    with pytest.raises(BadInput):
        validate_mappings(m, tool_count=4)


def test_validate_rejects_bad_tool_id():
    m = four()
    m[3].tool_id = 4
    with pytest.raises(BadInput):
        validate_mappings(m, tool_count=4)


def test_validate_rejects_duplicate_tool():
    m = four()
    m[1].tool_id = 0
    with pytest.raises(BadInput):
        validate_mappings(m, tool_count=4)


def test_header_roundtrip():
    m = four()
    raw = base64.b64decode(mappings_header(m)).decode()
    assert " " not in raw  # compact JSON
    assert json.loads(raw) == mappings_json(m)
    assert mappings_json(m)[0] == {
        "toolId": 0, "slotId": 1, "materialName": "PLA",
        "toolMaterialColor": "#FF0000", "slotMaterialColor": "#00FF00",
    }
