"""Project folder scaffolding: SPEC.md (what we want), PROJECT.md (state), log.md, CLAUDE.md and folders."""

from __future__ import annotations

from pathlib import Path

from print3d.managed import upsert_block

PRIVATE_DIR = "_private"  # personal details; ignored by git at the projects-folder root

SECTIONS = (
    ("People", f"Roles only (for example: parent; learner 'nickname') and the language to use. "
               f"Names and other personal details go in {PRIVATE_DIR}/, which git ignores."),
    ("Brief", "One line: what is being made. The full brief and every decision live in SPEC.md."),
    ("Source model (licence, author, URL)", "Where the model came from and under what licence."),
    ("Parameters", "Dimensions, filaments, slicer overrides."),
    ("Status", "Where the project stands right now."),
    ("Next step", "The single next action."),
)


SPEC_SECTIONS = (
    ("Goal", "What we want to make and why, in the user's words."),
    ("People", f"Roles only (who wants it, who uses it). Personal details go in {PRIVATE_DIR}/."),
    ("Requirements", "Size, colours, material, function, strength, look."),
    ("Constraints", "Printer limits, time, budget, licence."),
    ("Model", "Chosen source (licence, author, URL), or design from scratch."),
    ("Acceptance", "How we'll know it came out right."),
    ("Decisions", "Date: decision (reason). Newest last; add one for every choice made."),
    ("Open questions", "What still needs an answer."),
)

PROJECT_CLAUDE_MD = """\
This folder is one 3D print project, run with the 3d-print plugin.

1. Read `SPEC.md` first: it is the source of truth for what we want and why. Then `PROJECT.md` (state, files, next step) and the end of `log.md`.
2. Work through the plugin's skills (`print-project`, `prep-print`, `print-watch`). The projects folder's `CLAUDE.md` holds the shared rules.
3. When the user decides or changes anything, update `SPEC.md` (Decisions) in the same turn, and `PROJECT.md` Status and Next step.
4. Personal details only in `_private/`.
"""


def _write_if_missing(path: Path, text: str) -> None:
    if not path.exists():
        path.write_text(text, encoding="utf-8")


def init_project(dir: Path, title: str) -> Path:
    """Create the project layout; existing files are never overwritten."""
    dir = Path(dir)
    for sub in ("source", "preview", "print", PRIVATE_DIR):
        (dir / sub).mkdir(parents=True, exist_ok=True)
    title = title or dir.name
    body = "".join(f"\n## {name}\n\n_{hint}_\n" for name, hint in SECTIONS)
    _write_if_missing(dir / "PROJECT.md", f"# {title}\n{body}")
    _write_if_missing(dir / "log.md", f"# Log: {title}\n\nDated notes, newest last.\n")
    spec = "".join(f"\n## {name}\n\n_{hint}_\n" for name, hint in SPEC_SECTIONS)
    _write_if_missing(dir / "SPEC.md", f"# {title}\n{spec}")
    upsert_block(dir / "CLAUDE.md", PROJECT_CLAUDE_MD)
    return dir


_IGNORE_BLOCK = (
    "# Personal information (names, who uses a project, private notes): never committed.\n"
    f"{PRIVATE_DIR}/\n"
)


def ensure_private_ignored(root: Path) -> Path:
    """Make sure the projects folder's .gitignore ignores every _private/ area; keeps user lines."""
    path = Path(root) / ".gitignore"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if f"{PRIVATE_DIR}/" not in text.splitlines():
        sep = "" if not text or text.endswith("\n") else "\n"
        path.write_text(text + sep + _IGNORE_BLOCK, encoding="utf-8")
    return path
