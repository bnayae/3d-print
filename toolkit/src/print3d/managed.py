"""Managed blocks in user-owned Markdown files (CLAUDE.md).

The plugin owns only the text between BEGIN and END and replaces it on every run, which is
how project instructions evolve with the plugin. Everything outside the markers is the user's.
"""

from __future__ import annotations

import re
from pathlib import Path

BLOCK_VERSION = 1
BEGIN = f"<!-- 3d-print:begin v{BLOCK_VERSION} (managed by the 3d-print plugin; edits inside are replaced) -->"
END = "<!-- 3d-print:end -->"
_BLOCK = re.compile(r"<!-- 3d-print:begin[^>]*-->.*?<!-- 3d-print:end -->", re.S)


def upsert_block(path: Path, body: str) -> Path:
    """Insert the managed block, or replace an existing one (any version); keep the rest."""
    path = Path(path)
    block = f"{BEGIN}\n{body.strip()}\n{END}"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if _BLOCK.search(text):
        new = _BLOCK.sub(lambda _: block, text, count=1)
    else:
        new = (text.rstrip("\n") + "\n\n" if text.strip() else "") + block + "\n"
    if new != text:
        path.write_text(new, encoding="utf-8")
    return path


def has_current_block(path: Path, body: str) -> bool:
    path = Path(path)
    return path.exists() and f"{BEGIN}\n{body.strip()}\n{END}" in path.read_text(encoding="utf-8")
