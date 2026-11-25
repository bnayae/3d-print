import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_licenses.py"


@pytest.fixture(scope="module")
def check_licenses():
    spec = importlib.util.spec_from_file_location("check_licenses", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_no_copyleft_in_dependency_tree(check_licenses):
    assert check_licenses.main() == 0


def test_detects_gpl(check_licenses):
    assert check_licenses.classify("GNU General Public License v3 (GPLv3)") == "banned"
    assert check_licenses.classify("GNU Affero General Public License v3") == "banned"
    assert check_licenses.classify("GPL-2.0-only") == "banned"


def test_lgpl_is_listed_not_banned(check_licenses):
    text = "GNU Lesser General Public License v2 or later (LGPLv2+)"
    assert check_licenses.classify(text) == "lgpl"


@pytest.mark.parametrize(
    "text",
    ["MIT", "Apache-2.0", "BSD-3-Clause", "ISC", "MPL-2.0", "MIT-CMU", "HPND",
     "Python Software Foundation License", "The Unlicense"],
)
def test_permissive_is_ok(check_licenses, text):
    assert check_licenses.classify(text) == "ok"


def test_unknown(check_licenses):
    assert check_licenses.classify("Some Proprietary Thing") == "unknown"
    assert check_licenses.classify("") == "unknown"


def test_errors_contract():
    from print3d import errors

    e = errors.Print3dError("boom")
    assert (e.hint, e.exit_code, str(e)) == ("", 2, "boom")
    assert errors.EnvironmentProblem("x").exit_code == 3
    assert errors.BadInput("x").exit_code == 2
    assert errors.PrinterUnreachable("x", hint="h", exit_code=7).exit_code == 7
    for cls in (errors.PrinterUnreachable, errors.ControlRefused,
                errors.PrinterApiError, errors.BadInput, errors.EnvironmentProblem):
        assert issubclass(cls, errors.Print3dError)
