"""Configuration: ~/.config/3d-print/printer.env, overridden by env vars."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping

from print3d.errors import BadInput

NO_HOST_MESSAGE = "No printer address configured"


@dataclass(frozen=True)
class PrinterConfig:
    host: str
    serial: str = field(repr=False)
    check_code: str = field(repr=False)

    @property
    def has_http(self) -> bool:
        return bool(self.serial and self.check_code)

    def require_host(self) -> None:
        """Every network call starts here: there is deliberately no default address."""
        if not self.host.strip():
            raise BadInput(
                f"{NO_HOST_MESSAGE} \u2014 set AD5X_HOST in ~/.config/3d-print/printer.env "
                "(see docs/getting-started.md)"
            )

    def __repr__(self) -> str:
        return f"PrinterConfig(host={self.host!r}, serial=***, check_code=***)"


def home(env: Mapping[str, str] | None = None) -> Path:
    """Config directory: $PRINT3D_HOME or ~/.config/3d-print."""
    env = os.environ if env is None else env
    override = env.get("PRINT3D_HOME") or os.environ.get("PRINT3D_HOME")
    return Path(override) if override else Path.home() / ".config" / "3d-print"


def _read_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        values[key.strip()] = val.strip().strip('"').strip("'")
    return values


def load_printer_config(env: Mapping[str, str] = os.environ) -> PrinterConfig:
    file_values = _read_env_file(home(env) / "printer.env")

    def get(key: str, default: str = "") -> str:
        return env.get(key) or file_values.get(key) or default

    return PrinterConfig(
        host=get("AD5X_HOST"),
        serial=get("AD5X_SERIAL"),
        check_code=get("AD5X_CHECK_CODE"),
    )


DEFAULT_PROJECTS_DIR = Path.home() / "Documents" / "3d-print-projects"


def projects_dir(env: Mapping[str, str] = os.environ) -> Path:
    """Root for print projects: $PROJECTS_DIR, else PROJECTS_DIR in printer.env, else the default."""
    value = env.get("PROJECTS_DIR") or _read_env_file(home(env) / "printer.env").get("PROJECTS_DIR")
    return Path(value).expanduser() if value else DEFAULT_PROJECTS_DIR


def redact(text: str, cfg: PrinterConfig) -> str:
    for secret in (cfg.serial, cfg.check_code):
        if secret:
            text = text.replace(secret, "***")
    return text
