"""The הדפסה app's snapshot: what the print pane shows, without paths or secrets.

The app's installed copy on the Mac runs `3dp app snapshot` and saves the result to the
artifact's own storage, where the phone and browser copies read it. So only display fields
leave this machine: no file paths under the home folder, no printer serial or check code.
`app.json` (in the config folder) records where the app is published and from which files.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import PurePosixPath, Path

from print3d.config import home
from print3d.errors import BadInput

APP_DIR = Path(__file__).resolve().parents[3] / "app"
APP_FILES = ("index.html", "logic.js")
# Not "reason" (an unreachable printer's reason names its LAN address) nor "checked_at" (unused).
STATUS_KEYS = ("reachable", "state", "progress", "layer", "layers", "elapsed_s",
               "remaining_s", "nozzle", "bed", "error", "file", "slots", "active_slot")
BUILD_KEYS = ("seconds", "total_g", "colours", "mapping")


def _https(url) -> bool:
    return isinstance(url, str) and url.startswith("https://")


def snapshot(pane: dict | None, build: dict | None, status: dict | None) -> dict:
    out_pane = None
    if pane:
        out_pane = {k: pane[k] for k in ("title", "stage") if pane.get(k) is not None}
        todo = pane.get("todo")
        if isinstance(todo, dict):
            out_pane["todo"] = {"who": todo.get("who"), "text": todo.get("text", "")}
        if _https(pane.get("viewer_url")):
            out_pane["viewer_url"] = pane["viewer_url"]
    out_build = {k: build[k] for k in BUILD_KEYS if k in build} if build else None
    out_status = None
    if status:
        out_status = {k: status[k] for k in STATUS_KEYS if k in status}
        if isinstance(out_status.get("file"), str):
            out_status["file"] = PurePosixPath(out_status["file"]).name
    return {"pane": out_pane, "build": out_build, "status": out_status}


def _config() -> Path:
    return home() / "app.json"


def _files_hash() -> str:
    h = hashlib.sha256()
    try:
        for name in APP_FILES:
            h.update(name.encode())
            h.update((APP_DIR / name).read_bytes())
    except OSError:
        return ""  # no app files here: never matches a recorded hash
    return h.hexdigest()


def app_set(slug: str, url: str) -> dict:
    if not _https(url):
        raise BadInput(f"Not an https URL: {url!r}", hint="Give the artifact's claude.ai URL.")
    path = _config()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"slug": slug, "url": url, "sha256": _files_hash()}, indent=2) + "\n", encoding="utf-8")
    return app_where()


def app_where() -> dict:
    try:
        cfg = json.loads(_config().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"url": None, "slug": None, "stale": True}
    return {"url": cfg.get("url"), "slug": cfg.get("slug"), "stale": cfg.get("sha256") != _files_hash()}
