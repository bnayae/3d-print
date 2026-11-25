"""IFS material mappings: which printer slot (1..4) feeds which gcode tool (0..3)."""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass

from print3d.errors import BadInput

MAX_SLOTS = 4


@dataclass
class ToolMapping:
    tool_id: int  # 0-based
    slot_id: int  # 1-based IFS slot
    material: str
    tool_colour: str
    slot_colour: str


def mappings_json(m: list[ToolMapping]) -> list[dict]:
    return [
        {
            "toolId": x.tool_id,
            "slotId": x.slot_id,
            "materialName": x.material,
            "toolMaterialColor": x.tool_colour,
            "slotMaterialColor": x.slot_colour,
        }
        for x in m
    ]


def mappings_header(m: list[ToolMapping]) -> str:
    compact = json.dumps(mappings_json(m), separators=(",", ":"))
    return base64.b64encode(compact.encode()).decode()


def validate_mappings(m: list[ToolMapping], tool_count: int) -> None:
    if len(m) != tool_count:
        raise BadInput(
            f"The file uses {tool_count} tool(s) but {len(m)} mapping(s) were given.",
            hint="Give exactly one slot mapping for every colour/tool in the file.",
        )
    seen: set[int] = set()
    for x in m:
        if not 0 <= x.tool_id < MAX_SLOTS:
            raise BadInput(
                f"Tool id {x.tool_id} is out of range.", hint="Tool ids are 0-based, 0 to 3."
            )
        if not 1 <= x.slot_id <= MAX_SLOTS:
            raise BadInput(
                f"Slot {x.slot_id} is out of range.", hint="IFS slots are numbered 1 to 4."
            )
        if x.tool_id in seen:
            raise BadInput(
                f"Tool {x.tool_id} is mapped more than once.",
                hint="Map each tool to exactly one slot.",
            )
        seen.add(x.tool_id)
