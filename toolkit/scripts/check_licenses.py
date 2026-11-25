"""Licence gate: fail if any installed dependency is GPL/AGPL licensed.

Run with ``uv run python scripts/check_licenses.py``. LGPL is allowed but
listed; unrecognised licences produce a warning only.
"""

from __future__ import annotations

import re
import sys
from importlib import metadata
from typing import Literal

Verdict = Literal["ok", "lgpl", "banned", "unknown"]

OWN_PACKAGE = "print3d"
# A License field longer than this is licence text (bundled notices), not a name.
MAX_LICENSE_FIELD = 200

_LGPL = re.compile(r"\blgpl|lesser general public", re.I)
_GPL = re.compile(r"\b(a|l)?gpl|general public license", re.I)
_OK = re.compile(
    r"\bmit\b|mit-cmu|\bhpnd\b|\bapache\b|\bbsd\b|\bisc\b|\bmpl\b|mozilla public"
    r"|python software foundation|\bpsf\b|unlicense|public domain",
    re.I,
)


def classify(license_text: str) -> Verdict:
    """Classify a licence name or expression. LGPL is checked before GPL."""
    if not license_text.strip():
        return "unknown"
    if _LGPL.search(license_text):
        return "lgpl"
    if _GPL.search(license_text):
        return "banned"
    if _OK.search(license_text):
        return "ok"
    return "unknown"


def license_of(dist: metadata.Distribution) -> str:
    """Best available licence string: expression, short License field, classifiers."""
    meta = dist.metadata
    expression = (meta.get("License-Expression") or "").strip()
    if expression:
        return expression
    field = (meta.get("License") or "").strip()
    if field and "\n" not in field and len(field) <= MAX_LICENSE_FIELD:
        return field
    classifiers = [
        c.split("::")[-1].strip()
        for c in meta.get_all("Classifier") or []
        if c.startswith("License ::") and "OSI Approved" not in c.split("::")[-1]
    ]
    return "; ".join(classifiers)


def main() -> int:
    rows: list[tuple[str, str, str, Verdict]] = []
    for dist in metadata.distributions():
        name = dist.metadata.get("Name") or "?"
        if name.lower().replace("_", "-") == OWN_PACKAGE:
            continue
        text = license_of(dist)
        rows.append((name, dist.version, text or "(none)", classify(text)))
    rows.sort(key=lambda r: r[0].lower())

    width = max((len(r[0]) for r in rows), default=4)
    for name, version, text, verdict in rows:
        print(f"{verdict.upper():8} {name:<{width}} {version:<10} {text[:70]}")

    banned = [r for r in rows if r[3] == "banned"]
    for name, *_ in [r for r in rows if r[3] == "unknown"]:
        print(f"warning: unrecognised licence for {name}", file=sys.stderr)
    for name, *_ in [r for r in rows if r[3] == "lgpl"]:
        print(f"note: {name} is LGPL (allowed, listed)", file=sys.stderr)
    for name, *_ in banned:
        print(f"error: {name} has a banned (GPL/AGPL) licence", file=sys.stderr)
    return 1 if banned else 0


if __name__ == "__main__":
    sys.exit(main())
