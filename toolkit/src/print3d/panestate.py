"""The print pane's state file: which project, which stage, and whose turn it is.

The skills write it (`3dp pane set`); the pane's hooks module reads it every few seconds.
It lives in the per-user state folder ($XDG_STATE_HOME/3d-print/pane.json), not in a project.
"""

from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime
from pathlib import Path

from print3d.errors import BadInput

STAGES = ("idea", "model", "size", "slice", "ready", "printing", "feedback")
WHO = ("user", "claude", "none")


def state_path() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "3d-print" / "pane.json"


def read_state() -> dict | None:
    try:
        return json.loads(state_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _title(project: Path) -> str:
    try:
        for line in (project / "SPEC.md").read_text(encoding="utf-8").splitlines():
            if line.startswith("# "):
                return line[2:].strip()
    except OSError:
        pass
    return project.name


def set_state(project: Path, *, stage: str | None = None, todo: dict | None = None,
              viewer_url: str | None = None, build: Path | None = None) -> dict:
    project = Path(project).expanduser().resolve()
    if stage is not None and stage not in STAGES:
        raise BadInput(f"Unknown stage {stage!r}", hint=f"Use one of: {', '.join(STAGES)}.")
    if todo is not None and todo.get("who") not in WHO:
        raise BadInput(f"Unknown todo owner {todo.get('who')!r}", hint="Use user, claude or none.")
    old = read_state() or {}
    state = old if old.get("project") == str(project) else {}
    state["project"] = str(project)
    state["title"] = _title(project)
    views = project / "preview" / "pane" / "views.json"
    state["views"] = str(views) if views.is_file() else None
    for key, value in (("stage", stage), ("todo", todo), ("viewer_url", viewer_url),
                       ("build", str(Path(build).expanduser().resolve()) if build else None)):
        if value is not None:
            state[key] = value
    state["updated_at"] = datetime.now().isoformat(timespec="seconds")
    path = state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    return state
