"""The print-project environment: check it, and write the projects folder's managed files.

`3dp env --check` only reports; `3dp env` also creates the projects folder, its .gitignore
(_private/ areas) and the managed block in its CLAUDE.md. Never reads or prints secret values.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path

from print3d.config import _read_env_file, home, projects_dir
from print3d.errors import Print3dError
from print3d.managed import BEGIN, END, has_current_block, upsert_block  # noqa: F401  (re-exported)
from print3d.projectdir import (PRIVATE_DIR, PROJECT_CLAUDE_MD, enable_plugin, ensure_private_ignored, find_projects,
                                plugin_enabled, settings_path)
from print3d import solidcraft
from print3d.slicing import orca

PRINTER_KEYS = ("AD5X_HOST", "AD5X_SERIAL", "AD5X_CHECK_CODE")

PROJECTS_CLAUDE_MD = f"""\
# 3D print projects

Each sub-folder (grouping folders allowed, e.g. `harry-potter/sorting-hat`) is one print project, run with the **3d-print** plugin.

## Language and people
- Reply in Hebrew, right to left, in every message, unless the user asks for another language. The local profile `~/.config/3d-print/user.md` may set another default; it also holds the household roles.
- Right to left: start every line, bullet and heading with a real Hebrew word; Latin text, numbers, code, paths and URLs go mid-sentence. Never write direction marks (RLM, U+200F) in any form: the chat shows them as raw text such as `\\u200F`. No tables. Keep file names, commands and error codes unchanged.
- For each project find out who is using it and record the role under **People**. Names and other personal details go only in the project's `{PRIVATE_DIR}/`, which git ignores.

## Spec-driven projects
- `SPEC.md` is the source of truth for **what** we want and why. When the user describes or changes what they want, update it in the same turn (Goal, Requirements, Decisions …) and confirm the change in plain words.
- `PROJECT.md` is the **state** (status, files, next step); `log.md` is the dated history.
- To resume or reprint, start from `SPEC.md`, then `PROJECT.md`. Never depend on an old chat session.

## How to work
- Use the plugin's skills: `print-project` (start or resume), `print-design` (design in SolidCraft, live, with the loaded filaments as materials), `prep-print` (view, size, slice, upload, start), `print-watch` (running print, errors), `print-setup` (this environment).
- The user does no technical steps: Claude slices, packages and configures. Show the result (3D viewer, time, filament) before printing.
- Starting a print (upload, clear plate, start) needs **no OK**: once the build is done, print it and report what started. Wait only when the printer is busy, the camera shows something on the plate, or glue is needed first. Every upload goes under a new name on the printer; never start an older copy already there. Never print a build that warns it may hang the printer (adaptive cubic infill or infill combination): build again with the settings the warning names. If the printer hangs on "uploading file", follow print-watch's recovery playbook.
- Other physical printer actions (load, heat, level, pause, cancel): recommend and explain, get one clear OK, act, verify, report.
- No filament feed test before a print and no pre-print questions. No reassurance padding.
- Every print gets the 3D viewer (scale freely, fit to bed) before slicing and again with the exact estimate. With it, offer the fill options (`3dp fill-options`: grams and time from solid to almost hollow, with your pick): use as little filament as the part's strength allows.
- Keep the print pane ("הדפסה", beside the chat) current with `3dp pane set` at every stage, as the skills say. It shows the print's status and **↗ SolidCraft** (asks Claude to open the design); it never starts a print itself. `/print-pane` opens it.
- Third-party models: record licence, author and URL in `SPEC.md` (Model). Personal use only; never into a public repo.
"""


@dataclass
class Check:
    name: str
    ok: bool
    detail: str
    fix: str = ""


def _orca_check() -> Check:
    try:
        path = orca.find_orca()
        return Check("OrcaSlicer", True, str(path))
    except Print3dError as e:
        return Check("OrcaSlicer", False, str(e), e.hint or orca.INSTALL_HINT)


def _solidcraft_check() -> Check:
    try:
        return Check("SolidCraft", True, str(solidcraft.find_cli()))
    except Print3dError as e:
        return Check("SolidCraft", False, str(e), e.hint or solidcraft.INSTALL_HINT)


def _printer_check(cfg_home: Path) -> Check:
    path = cfg_home / "printer.env"
    if not path.is_file():
        return Check("printer config", False, f"{path} is missing",
                     f"Create {path} with {', '.join(PRINTER_KEYS)} (see docs/getting-started.md).")
    values = _read_env_file(path)
    missing = [k for k in PRINTER_KEYS if not values.get(k)]
    if missing:
        return Check("printer config", False, f"missing keys: {', '.join(missing)}",
                     f"Add {', '.join(missing)} to {path}.")
    return Check("printer config", True, f"{path} has {', '.join(PRINTER_KEYS)}")


def _templates_check(cfg_home: Path) -> Check:
    tdir = cfg_home / "templates"
    found = sorted(p.parent.name for p in tdir.glob("*/template.gcode.3mf")) if tdir.is_dir() else []
    if not found:
        return Check("slicing templates", False, "no template installed",
                     "Find an OrcaSlicer export on this computer (mdfind -name .gcode.3mf) and run "
                     "3dp setup --from <file> --material PLA.")
    return Check("slicing templates", True, "materials: " + ", ".join(found))


def run_env(write: bool, projects: bool = False) -> dict:
    cfg_home, root = home(), projects_dir()
    written: list[str] = []
    if write:
        root.mkdir(parents=True, exist_ok=True)
        ignore = root / ".gitignore"
        before = ignore.read_text(encoding="utf-8") if ignore.exists() else None
        ensure_private_ignored(root)
        if ignore.read_text(encoding="utf-8") != before:
            written.append(str(ignore))
        claude = root / "CLAUDE.md"
        if not has_current_block(claude, PROJECTS_CLAUDE_MD):
            upsert_block(claude, PROJECTS_CLAUDE_MD)
            written.append(str(claude))
        if enable_plugin(root):
            written.append(str(settings_path(root)))
    refreshed: list[str] = []
    skipped: list[dict] = []
    if write and projects:
        for project in find_projects(root):
            try:
                enable_plugin(project)
            except ValueError as e:  # a settings file we can't read: leave it, report it, go on
                skipped.append({"path": str(project), "reason": str(e)})
                continue
            upsert_block(project / "CLAUDE.md", PROJECT_CLAUDE_MD)
            refreshed.append(str(project))

    ignore_ok = (root / ".gitignore").is_file() and f"{PRIVATE_DIR}/" in (root / ".gitignore").read_text(encoding="utf-8").splitlines()
    profile = cfg_home / "user.md"
    checks = [
        Check("projects folder", root.is_dir(), str(root), "" if root.is_dir() else "Run 3dp env to create it."),
        Check("private areas ignored", ignore_ok, f"{root / '.gitignore'}", "" if ignore_ok else "Run 3dp env."),
        Check("projects CLAUDE.md", has_current_block(root / "CLAUDE.md", PROJECTS_CLAUDE_MD),
              str(root / "CLAUDE.md"), "" if has_current_block(root / "CLAUDE.md", PROJECTS_CLAUDE_MD) else "Run 3dp env to write or update it."),
        Check("plugin enabled here", plugin_enabled(root), str(settings_path(root)),
              "" if plugin_enabled(root) else "Run 3dp env: the plugin loads only where this is set."),
        _printer_check(cfg_home),
        _orca_check(),
        _solidcraft_check(),
        _templates_check(cfg_home),
        Check("user profile", profile.is_file(), str(profile),
              "" if profile.is_file() else "Ask the user's preferred language and household roles, then write it."),
    ]
    out = {"checks": [asdict(c) for c in checks], "written": written,
           "ready": all(c.ok for c in checks)}
    if projects:
        out["projects"] = refreshed
        out["skipped"] = skipped
    return out
