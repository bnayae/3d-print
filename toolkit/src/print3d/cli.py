"""`3dp`: argument parsing and the JSON envelope. Orchestration lives in print3d.pipeline."""

from __future__ import annotations

import argparse
import json
import os
import sys
import traceback
from pathlib import Path

from print3d import appsnap, panestate, pipeline, solidcraft, status
from print3d.config import load_printer_config
from print3d.config import projects_dir
from print3d.environment import run_env
from print3d.viewer import DEFAULT_TRIANGLES, build_viewer
from print3d.errors import BadInput, EnvironmentProblem, Print3dError
from print3d.inspect import inspect_file
from print3d.projectdir import ensure_private_ignored, init_project
from print3d.slicing.template import setup_template


class _Parser(argparse.ArgumentParser):
    def error(self, message):  # argparse would print usage and exit 2 with no JSON
        raise BadInput(message, hint=f"Run: {self.prog} --help")


def _add_project_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--part", action="append", default=[], metavar="STL:NAME:FILAMENT", required=True)
    p.add_argument("--colour", action="append", default=[], metavar="#RRGGBB", help="one per filament, in order")
    p.add_argument("--material", default="PLA")
    p.add_argument("--set", action="append", default=[], dest="overrides", metavar="KEY=VALUE")
    p.add_argument("--bed-centre", default="110,110", metavar="X,Y")
    p.add_argument("--title", default="")
    p.add_argument("--scale", default=None, metavar="FACTOR|X,Y,Z", help="0.8, 80%% or per-axis 1,1,0.5")
    p.add_argument("--fit", default=None, choices=None, metavar="bed", help="largest size that fits the bed")
    p.add_argument("--slots", default=None, metavar="1,3", help="IFS slot for each filament, in order (build only)")
    p.add_argument("--discard-slicer-changes", action="store_true",
                   help="build: overwrite a project that was changed in OrcaSlicer")
    p.add_argument("-o", "--out", required=True, type=Path)


def build_parser() -> argparse.ArgumentParser:
    ap = _Parser(prog="3dp", description="FlashForge AD5X slicing toolkit; prints one JSON envelope.")
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("setup", help="install an OrcaSlicer GUI export as the template for a material")
    p.add_argument("--from", dest="source", required=True, type=Path)
    p.add_argument("--material", default="PLA")
    p = sub.add_parser("init", help="create a project folder")
    p.add_argument("dir", type=Path)
    p.add_argument("--title", default="")
    p = sub.add_parser("env", help="check the print-project environment and write its managed files")
    p.add_argument("--check", action="store_true", help="report only; write nothing")
    p.add_argument("--projects", action="store_true",
                   help="also refresh every project folder (its CLAUDE.md block and plugin setting)")
    p = sub.add_parser("inspect", help="analyse an STL or 3MF")
    p.add_argument("file", type=Path)
    _add_project_args(sub.add_parser("project", help="build an Orca project 3MF"))
    p = sub.add_parser("slice", help="slice a project 3MF with OrcaSlicer")
    p.add_argument("project", type=Path)
    p.add_argument("-o", "--out", type=Path)
    p = sub.add_parser("package", help="wrap sliced G-code into an AD5X .gcode.3mf")
    p.add_argument("gcode", type=Path)
    p.add_argument("--project", required=True, type=Path)
    p.add_argument("-o", "--out", required=True, type=Path)
    _add_project_args(sub.add_parser("build", help="project, slice and package in one go"))
    sub.add_parser("status", help="printer state as JSON (read-only)")
    p = sub.add_parser("solidcraft-materials", help="the loaded filaments as SolidCraft materials to create or edit")
    p.add_argument("--existing", action="append", default=[], metavar="NAME",
                   help="a material the open design already has (repeat)")
    p = sub.add_parser("reslice", help="slice a project as saved in OrcaSlicer and package it again")
    p.add_argument("project", type=Path)
    p = sub.add_parser("app", help="the הדפסה app: its snapshot and where it is published")
    app = p.add_subparsers(dest="app_command", required=True)
    p = app.add_parser("snapshot", help="what the app shows, without paths or secrets")
    p.add_argument("--status", action="store_true", help="also poll the printer")
    app.add_parser("where", help="the app's URL and whether its files changed since publishing")
    p = app.add_parser("set", help="record where the app is published")
    p.add_argument("--slug", required=True)
    p.add_argument("--url", required=True)
    p = sub.add_parser("pane", help="the print pane's state file")
    pane = p.add_subparsers(dest="pane_command", required=True)
    pane.add_parser("where", help="print the state file's path")
    pane.add_parser("show", help="print the current state")
    p = pane.add_parser("set", help="set the project, stage, todo, viewer URL or build")
    p.add_argument("--project", required=True, type=Path)
    p.add_argument("--stage", choices=panestate.STAGES)
    who = p.add_mutually_exclusive_group()
    who.add_argument("--todo-user", metavar="TEXT", help="what the user needs to do now")
    who.add_argument("--todo-claude", metavar="TEXT", help="what Claude is doing now")
    who.add_argument("--todo-none", action="store_true", help="nothing to do")
    p.add_argument("--todo-reply", metavar="TEXT", help="with --todo-user: the text its button sends")
    p.add_argument("--viewer-url")
    p.add_argument("--build", type=Path, help="print/build.json, for the ready-to-print card")
    p = sub.add_parser("preview", help="write the 3D viewer page (scale and fit to bed)")
    p.add_argument("--part", action="append", default=[], metavar="STL:NAME:FILAMENT", required=True)
    p.add_argument("--colour", action="append", default=[], metavar="#RRGGBB")
    p.add_argument("--title", default="")
    p.add_argument("--credit", default="", help="model credit line, e.g. 'by Jane, CC BY-NC'")
    p.add_argument("--build", type=Path, help="build.json from 3dp build, for the time/filament estimate")
    p.add_argument("--triangles", type=int, default=DEFAULT_TRIANGLES, help="display triangle budget")
    p.add_argument("-o", "--out", required=True, type=Path)
    return ap


def _project_inputs(a):
    parts = [pipeline.parse_part(s) for s in a.part]
    filaments = pipeline.make_filaments(a.colour, a.material)
    return (parts, filaments, a.material, a.out, pipeline.parse_bed_centre(a.bed_centre),
            a.title, pipeline.parse_overrides(a.overrides))


def _app(a) -> dict:
    if a.app_command == "where":
        return appsnap.app_where()
    if a.app_command == "set":
        return appsnap.app_set(a.slug, a.url)
    pane = panestate.read_state()
    build = None
    if pane and pane.get("build"):
        try:
            build = json.loads(Path(pane["build"]).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            build = None
    printer = status.read_status(load_printer_config()) if a.status else None
    return appsnap.snapshot(pane, build, printer)


def _pane(a) -> dict:
    if a.pane_command == "where":
        return {"path": str(panestate.state_path())}
    if a.pane_command == "show":
        return panestate.read_state() or {}
    if a.todo_reply and not a.todo_user:
        raise BadInput("--todo-reply needs --todo-user", hint="Only a user todo has a reply button.")
    todo = None
    if a.todo_user:
        todo = {"who": "user", "text": a.todo_user, "reply": a.todo_reply}
    elif a.todo_claude:
        todo = {"who": "claude", "text": a.todo_claude, "reply": None}
    elif a.todo_none:
        todo = {"who": "none", "text": "", "reply": None}
    return panestate.set_state(a.project, stage=a.stage, todo=todo, viewer_url=a.viewer_url, build=a.build)


def _run(a, warnings: list[str]) -> tuple[dict, str | None]:
    """Returns (outputs, method)."""
    if a.command == "setup":
        t = setup_template(a.source, a.material)
        return {"material": t.material, "template": str(t.package_path), "orca_version": t.orca_version}, None
    if a.command == "init":
        # A relative folder name lands under the projects folder; an absolute path is used as-is.
        target = a.dir.expanduser()
        if not target.is_absolute():
            root = projects_dir()
            root.mkdir(parents=True, exist_ok=True)
            ensure_private_ignored(root)
            target = root / target
        return {"dir": str(init_project(target, a.title))}, None
    if a.command == "preview":
        parts = [pipeline.parse_part(x) for x in a.part]
        filaments = pipeline.make_filaments(a.colour, "PLA")
        return build_viewer(parts, filaments, a.out, a.title, a.credit, a.build, a.triangles), \
            "vertex-clustering simplification for display only"
    if a.command == "pane":
        return _pane(a), None
    if a.command == "reslice":
        return pipeline.reslice(a.project), None
    if a.command == "app":
        return _app(a), None
    if a.command == "solidcraft-materials":
        printer = status.read_status(load_printer_config())
        if not printer.get("reachable"):
            why = f" ({printer['reason']})" if printer.get("reason") else ""
            raise EnvironmentProblem(f"The printer can't be read, so neither can its filaments{why}",
                                     hint="Keep the materials the design already has; sync again when the printer is on.")
        return {"materials": solidcraft.plan_materials(printer.get("slots") or [], a.existing)}, None
    if a.command == "status":
        return status.read_status(load_printer_config()), None
    if a.command == "env":
        return run_env(write=not a.check, projects=a.projects), None
    if a.command == "inspect":
        return inspect_file(a.file), "trimesh mesh analysis"
    if a.command == "project":
        args = _project_inputs(a)
        scale = pipeline.resolve_scale(args[0], a.scale, a.fit)
        return {"project": str(pipeline.create_project(*args, warnings, scale)), "scale": list(scale)}, None
    if a.command == "slice":
        outdir = a.out or a.project.parent / "slice"
        r = pipeline.slice_stage(a.project, outdir)
        return {"gcode": str(r.gcode), "seconds": r.seconds, "used_g": r.used_g,
                "total_g": r.total_g, "log": str(r.log)}, None
    if a.command == "package":
        return {"package": str(pipeline.package_stage(a.gcode, a.project, a.out))}, None
    args = _project_inputs(a)
    slots = pipeline.parse_slots(a.slots, len(args[1]))
    return pipeline.build_all(*args, warnings, pipeline.resolve_scale(args[0], a.scale, a.fit), slots,
                              discard_slicer_changes=a.discard_slicer_changes), None  # build


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    command = argv[0] if argv and not argv[0].startswith("-") else ""
    warnings: list[str] = []
    try:
        args = build_parser().parse_args(argv)
        command = args.command
        outputs, method = _run(args, warnings)
        env = {"ok": True, "command": command, "outputs": outputs, "warnings": warnings,
               "method": method, "assumptions": []}
        code = 0
    except Print3dError as e:
        env = {"ok": False, "command": command, "outputs": {}, "warnings": warnings, "method": None,
               "assumptions": [], "error": str(e), "hint": e.hint}
        code = e.exit_code
    except Exception as e:  # a bug, not a user error: still answer with the JSON envelope
        if os.environ.get("PRINT3D_DEBUG") == "1":
            traceback.print_exc()
        env = {"ok": False, "command": command, "outputs": {}, "warnings": warnings, "method": None,
               "assumptions": [], "error": f"unexpected error: {type(e).__name__}: {e}",
               "hint": "This is a bug \u2014 please report it with the command you ran."}
        code = 3
    print(json.dumps(env, ensure_ascii=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
