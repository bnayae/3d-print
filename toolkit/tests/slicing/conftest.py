from pathlib import Path

import pytest

from fixtures_gen import make_synthetic_template


@pytest.fixture
def synthetic_template(tmp_path) -> Path:
    return make_synthetic_template(tmp_path / "gui" / "pkg.gcode.3mf")
