"""Project folder scaffolding: source/ preview/ print/, PROJECT.md and log.md."""

from __future__ import annotations

from pathlib import Path

SECTIONS = (
    ("People", "Who uses this project (an adult or a child) and the language to use with them."),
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
    for sub in ("source", "preview", "print"):
        (dir / sub).mkdir(parents=True, exist_ok=True)
    title = title or dir.name
    body = "".join(f"\n## {name}\n\n_{hint}_\n" for name, hint in SECTIONS)
    _write_if_missing(dir / "PROJECT.md", f"# {title}\n{body}")
    _write_if_missing(dir / "log.md", f"# Log: {title}\n\nDated notes, newest last.\n")
    return dir
