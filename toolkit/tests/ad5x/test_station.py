import pytest

from print3d.ad5x import station
from print3d.ad5x.station import SlotInfo, cancel_load, load_slot, set_slot, slots, unload_slot
from print3d.errors import BadInput, PrinterUnreachable


def state(action=0, step=0, error="", current_load=0):
    return {
        "errorCode": error,
        "matlStationInfo": {
            "stateAction": action,
            "stateStep": step,
            "currentLoadSlot": current_load,
            "slotInfos": [],
        },
    }


class FakeHttp:
    """Mimics HttpClient: detail() returns the whole reply, scripted per call."""

    def __init__(self, states=()):
        self.states = list(states)
        self.calls = []

    def detail(self):
        s = self.states.pop(0) if len(self.states) > 1 else self.states[0]
        if isinstance(s, Exception):
            raise s
        return {"code": 0, "detail": s}

    def control(self, cmd, args):
        self.calls.append((cmd, args))
        return {"code": 0}


class Clock:
    def __init__(self, step=1.0):
        self.now = 0.0
        self.step = step

    def __call__(self):
        return self.now

    def sleep(self, s):
        self.now += s * self.step


def run(fn, http, **kw):
    c = Clock()
    return fn(http, 4, sleep=c.sleep, clock=c, **kw)


def test_load_sends_ms_cmd():
    http = FakeHttp([state(1, 2), state(1, 6)])
    run(load_slot, http)
    assert http.calls == [("ms_cmd", {"action": 0, "slot": 4})]


def test_load_waits_until_step_6():
    http = FakeHttp([state(1, 2), state(1, 2), state(1, 3), state(1, 6)])
    r = run(load_slot, http)
    assert r.ok and r.steps == [2, 3, 6] and r.error is None and r.slot == 4


def test_load_no_wait_returns_immediately():
    http = FakeHttp([state()])
    r = run(load_slot, http, wait=False)
    assert r.ok and r.steps == []


def test_load_reports_printer_error():
    http = FakeHttp([state(1, 2), state(1, 3, error="E0103")])
    r = run(load_slot, http)
    assert not r.ok and "E0103" in r.error and r.steps == [2, 3]


def test_load_timeout():
    http = FakeHttp([state(1, 2)])
    r = run(load_slot, http, timeout=180)
    assert not r.ok and r.error == "timeout" and r.seconds >= 180


def test_unload_action_1():
    http = FakeHttp([state(2, 4), state(2, 6)])
    r = run(unload_slot, http)
    assert http.calls == [("ms_cmd", {"action": 1, "slot": 4})]
    assert r.ok


def test_cancel_uses_current_load_slot():
    http = FakeHttp([state(1, 2, current_load=3)])
    cancel_load(http)
    assert http.calls == [("ms_cmd", {"action": 2, "slot": 3})]


def test_cancel_without_load_uses_slot_0():
    http = FakeHttp([state()])
    cancel_load(http)
    assert http.calls == [("ms_cmd", {"action": 2, "slot": 0})]


@pytest.mark.parametrize("slot", [0, 5, -1])
def test_slot_range_validated(slot):
    http = FakeHttp([state()])
    for call in (
        lambda: load_slot(http, slot),
        lambda: unload_slot(http, slot),
        lambda: set_slot(http, slot, "PLA", "#FFFFFF"),
    ):
        with pytest.raises(BadInput):
            call()
    assert http.calls == []


def test_set_slot_sends_msconfig():
    http = FakeHttp()
    assert set_slot(http, 2, "PETG", "#067749") == []
    assert http.calls == [("msConfig_cmd", {"slot": 2, "mt": "PETG", "rgb": "#067749"})]


def test_set_slot_validates_material():
    with pytest.raises(BadInput):
        set_slot(FakeHttp(), 1, "WOOD", "#FFFFFF")


def test_set_slot_validates_colour_format():
    with pytest.raises(BadInput):
        set_slot(FakeHttp(), 1, "PLA", "red")


def test_set_slot_unknown_colour_warns():
    http = FakeHttp()
    warnings = set_slot(http, 1, "PLA", "#123456")
    assert len(warnings) == 1 and "#123456" in warnings[0]
    assert http.calls  # still sent


def test_set_slot_known_colour_case_insensitive():
    assert set_slot(FakeHttp(), 1, "pla", "#f98d33") == []


def test_slots_parses_detail():
    detail = {
        "matlStationInfo": {
            "slotInfos": [
                {"slotId": 1, "hasFilament": True, "materialName": "PLA", "materialColor": "#FFFFFF"},
                {"slotId": 2, "hasFilament": False, "materialName": "", "materialColor": ""},
                {"slotId": 3, "hasFilament": True, "materialName": "PETG", "materialColor": "#067749"},
                {"slotId": 4, "hasFilament": False, "materialName": "", "materialColor": ""},
            ]
        }
    }
    result = slots(detail)
    assert len(result) == 4
    assert result[0] == SlotInfo(1, True, "PLA", "#FFFFFF")
    assert result[1].has_filament is False


def test_slots_without_station_is_empty():
    assert slots({}) == []


def test_constants():
    assert station.MATERIALS[0] == "PLA" and len(station.KNOWN_COLOURS) == 4


def test_stale_step_6_is_ignored():
    http = FakeHttp([state(1, 6), state(1, 6), state(1, 2), state(1, 3), state(1, 6)])
    r = run(load_slot, http)
    assert r.ok and r.steps == [2, 3, 6] and r.seconds >= 2


def test_fast_finish_accepted_after_grace():
    http = FakeHttp([state(1, 6)])
    r = run(load_slot, http)
    assert r.ok and r.seconds >= station.STALE_GRACE


def test_stale_step_6_with_wrong_action_times_out():
    http = FakeHttp([state(2, 6)])
    r = run(load_slot, http, timeout=30)
    assert not r.ok and r.error == "timeout"


def test_transient_unreachable_is_tolerated():
    boom = PrinterUnreachable("down", hint="check wifi")
    http = FakeHttp([state(1, 2), boom, boom, state(1, 3), state(1, 6)])
    r = run(load_slot, http)
    assert r.ok and r.steps == [2, 3, 6]


def test_persistent_unreachable_returns_result():
    boom = PrinterUnreachable("down", hint="check wifi")
    http = FakeHttp([state(1, 2), boom])
    r = run(load_slot, http)
    assert not r.ok and r.steps == [2] and "unreachable" in r.error and "check wifi" in r.error
    assert http.calls == [("ms_cmd", {"action": 0, "slot": 4})]


def test_firmware_318_observed_load_sequence():
    # Real AD5X fw 3.1.8, slot 1: a leftover step 6 from the last load, then steps 1,2,3,6
    # over ~139 s, and stateAction back to 0 at the end. It must finish inside LOAD_TIMEOUT.
    seq = [state(0, 6)] * 3 + [state(1, 1)] * 20 + [state(1, 2)] * 60 + [state(1, 3)] * 55
    http = FakeHttp(seq + [state(1, 6), state(0, 6)])
    r = run(load_slot, http)
    assert r.ok and r.steps == [1, 2, 3, 6] and r.error is None
    assert r.seconds < station.LOAD_TIMEOUT
