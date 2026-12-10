# AD5X protocol notes (firmware 3.1.8)

What we have confirmed on a real FlashForge AD5X with firmware **3.1.8-1.1.1** and the 4-slot IFS, in LAN Only mode. Re-run the read-only part with:

```bash
uv run --project toolkit python scripts/probe_ad5x.py read
```

Verdicts: **works** (seen working on 3.1.8), **differs** (works, but not as older docs said), **not tested** (implemented from the 1.2.1 docs, not yet seen on 3.1.8), **missing**.

## Read-only

| Call | Verdict | Notes |
| --- | --- | --- |
| TCP 8899 `~M115` `~M105` `~M119` `~M27` | works | Machine type, temperatures (`T0` nozzle, `B` bed), `MachineStatus: READY`, print byte progress. |
| HTTP 8898 `/detail` | works | Fields we use: `status`, `errorCode`, `firmwareVersion`, `rightTemp`/`rightTargetTemp` (nozzle), `platTemp`, `printProgress`, `printLayer`, `matlStationInfo`. |
| HTTP 8898 `/gcodeList` | works | Each file has `gcodeToolCnt`, `gcodeToolDatas` (`toolId` 0-based, `slotId`, `materialName`, `materialColor`) and `useMatlStation`. |
| Camera 8080 `/?action=stream` | missing (on this unit) | The camera is an optional add-on. Without it, `/detail` shows `camera: 2` and an empty `cameraStreamUrl`, and port 8080 refuses connections. Verify through the progress fields instead. |

Formats:

- Colours are `#RRGGBB`, upper-case, the same in `slotInfos` and `gcodeToolDatas`.
- Idle IFS: `stateAction 0`, and `stateStep` stays at the **last** value (6 after a load). A step 6 on its own does not mean the current load finished.

## Filament (IFS)

| Call | Verdict | Notes |
| --- | --- | --- |
| `ms_cmd` load (action 0) | **differs** | `stateStep` went **1 → 2 → 3 → 6** (older docs: 2 → 3 → 6). Slot 1 took **139 s**. Afterwards `currentLoadSlot` and `currentSlot` are 1, and the nozzle heater is off, cooling from about 218 °C. The toolkit waits up to 300 s. |
| `ms_cmd` unload (action 1) | not tested | Skipped on purpose; a multi-colour print unloads on every colour change. |
| `ms_cmd` cancel (action 2) | not tested | |
| `msConfig_cmd` (set slot material/colour) | not tested | |

## Motion, temperature, print

| Call | Verdict |
| --- | --- |
| `extrudeCtrl_cmd`, `homingCtrl_cmd`, `calibration_cmd` (G29 leveling) | not tested |
| `stateCtrl_cmd setClearPlatform` | not tested |
| `/uploadGcode` | works. The file appears in `/gcodeList` a moment after the upload returns, so poll for it. **Hangs on "uploading file" / "unpacking file"** after the start, until a power cycle, on fw 3.1.8. A one-off hang leaves the stored copy broken; the same bytes under a new name printed (2026-11-29, 12-03), so the `upload` tool always picks a new name. A file sliced with adaptive cubic infill and `infill_combination` hung 5 times in 6 whatever the name, leveling or upload path (also `printNow` in one request), and printed once re-sliced with crosshatch (2026-12-07). |
| `/printGcode` with `materialMappings` | works (starts, levels first, reports `printLayer`). |
| One-colour print from an IFS slot | **differs**: `useMatlStation false` with one mapping makes the printer go through the motions with **no filament** (`currentLoadSlot` drops to 0). Send `useMatlStation true` and `gcodeToolCnt 1`, as for multi-colour. Verified on slot 3: while warming up `currentLoadSlot` still shows the previous slot (1) for minutes, and it switches to the mapped slot when layer 1 starts, so don't judge the mapping from warm-up readings. |

## Known colours

`KNOWN_COLOURS` in `toolkit/src/print3d/ad5x/station.py` holds the four colours seen in the slots so far: `#161616`, `#067749`, `#F98D33` and `#FFFFFF`. The full palette from the printer's screen has not been recorded. Setting any other colour still works and gives a warning.
