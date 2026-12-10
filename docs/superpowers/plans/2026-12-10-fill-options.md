# Fill Options Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `3dp fill-options` slices a print with 2–4 fill options and reports grams and time per option, so prep-print can offer the choice in its size message.

**Architecture:** A new module `print3d/fill.py` holds the option set and runs `pipeline.build_all` once per option into `print/fill/<key>/`. The CLI exposes it with the same arguments as `build`. Skills and docs explain when to ask and how to apply the choice.

**Tech Stack:** Python 3.10+, uv, pytest, the existing FakeRunner for OrcaSlicer.

**Spec:** `docs/superpowers/specs/2026-12-10-fill-options-design.md`

## Global Constraints

- Only fills known to be safe on the AD5X are offered without a test: crosshatch with `infill_combination=0`. Lightning is offered as `tested_on_printer: false`.
- Skip the choice when strongest and lightest tested options differ by under 10 g or under 10%.
- The chat stays Hebrew, right-aligned; repo text English.
- Every feature commit bumps the patch version in `.claude-plugin/plugin.json`.

## Review Focus

- A user `--set sparse_infill_density=…` together with fill-options: the option's fill keys win, the user's other keys stay. Test: `test_option_overrides_win_over_user_fill_keys`.
- A tiny part where all options weigh nearly the same: `worth_asking` false. Test: `test_small_difference_is_not_worth_asking`.
- Lightning gaining a hang: it is never the default pick while untested (skill rule; no code test).
- Warnings from one option (hang risk, unapplied setting) must say which option. Test: `test_warnings_name_the_option`.
- Re-running fill-options must not trip the "changed in OrcaSlicer" guard: it passes `discard_slicer_changes=True` for its own folders. Test: `test_fill_options_runs_twice`.

---

### Task 1: `print3d/fill.py` and `3dp fill-options`

**Files:**
- Create: `toolkit/src/print3d/fill.py`
- Modify: `toolkit/src/print3d/cli.py` (parser + `_run`)
- Test: `toolkit/tests/test_fill.py`

**Interfaces:**
- Consumes: `pipeline.build_all(parts, filaments, material, project, bed_centre, title, overrides, warnings, scale, slots, discard_slicer_changes) -> dict` (`seconds`, `total_g`, `package`).
- Produces: `FILL_OPTIONS: dict[str, dict]` (keys `strong`, `balanced`, `light`, `hollow`; each `label`, `set: dict[str,str]`, `strength`, `tested_on_printer: bool`); `fill_options(parts, filaments, material, out: Path, bed_centre, title, overrides, scale, slots) -> dict` returning `{"options": [ {key,label,set,seconds,total_g,strength,tested_on_printer,package,warnings} ], "worth_asking": bool}`.

Option values: strong `sparse_infill_density=30%, sparse_infill_pattern=crosshatch`; balanced `10%, crosshatch`; light `5%, crosshatch`; hollow `10%, lightning`. All also set `infill_combination=0`. Each builds to `out.parent / "fill" / key / out.name`.

- [ ] Step 1: tests in `test_fill.py` with FakeRunner (FakeRunner returns the same grams for all, so patch `orca.slice_project` per option where weights must differ): `test_each_option_builds_in_its_own_folder` (4 packages under `print/fill/<key>/`, each `set` reached the project), `test_option_overrides_win_over_user_fill_keys`, `test_small_difference_is_not_worth_asking`, `test_big_difference_is_worth_asking`, `test_warnings_name_the_option`, `test_fill_options_runs_twice`, and a CLI test `test_cli_fill_options_envelope`.
- [ ] Step 2: run `uv run pytest tests/test_fill.py -q`: fails, no module.
- [ ] Step 3: implement `fill.py`; add `fill-options` to the parser with `_add_project_args` and route it in `_run`.
- [ ] Step 4: `uv run pytest -q`: all pass.
- [ ] Step 5: real check on the Winterland landscape (scratchpad output): grams match the 2026-12-10 table within a few grams.

### Task 2: skills and docs

**Files:** `skills/prep-print/SKILL.md` (Step 1, 3a, 3b, 3c), new `skills/prep-print/references/fill-options.md`, `skills/print-design/references/design-for-print.md`, `docs/printing.md`, repo `CLAUDE.md` (fast-path line), `toolkit/src/print3d/environment.py` block, `.claude-plugin/plugin.json` (0.2.43).

- [ ] Step 1: prep-print 3a runs `3dp fill-options` before the viewer message when the print is not tiny; the message lists the options in one line each with grams and time, marks Claude's pick, and asks size and fill in one reply. 3b reads the fill choice; 3c builds with the option's `--set`, or reuses its package when the size is unchanged.
- [ ] Step 2: `fill-options.md`: how to pick (purpose from SPEC.md), what each option means for strength, the lightning test (a small test print; on success mark `tested_on_printer=True` in code; on a hang add lightning to `HANG_RISKS`), and the Winterland numbers as the example.
- [ ] Step 3: design-for-print rule for massive designed bodies.
- [ ] Step 4: docs/printing.md step 4 mentions the fill choice; CLAUDE.md and the environment block mention it in one line.
- [ ] Step 5: tests pass; commit.
