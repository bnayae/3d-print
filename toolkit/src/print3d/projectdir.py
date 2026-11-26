"""Project folder scaffolding: source/ preview/ print/, PROJECT.md and log.md."""

from __future__ import annotations

from pathlib import Path

PRIVATE_DIR = "_private"  # personal details; ignored by git at the projects-folder root

SECTIONS = (
    ("People", f"Roles only (for example: parent; learner 'nickname') and the language to use. "
               f"Names and other personal details go in {PRIVATE_DIR}/, which git ignores."),
    ("Brief", "What is being made and why; size, colours, material."),
    ("Decisions", "Choices made and the reason for each."),
    ("Source model (licence, author, URL)", "Where the model came from and under what licence."),
    ("Parameters", "Dimensions, filaments, slicer overrides."),
    ("Status", "Where the project stands right now."),
    ("Next step", "The single next action."),
)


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
