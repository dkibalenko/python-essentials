"""
Lab infrastructure — you don't need to edit this file.

Adds a `--mutant NAME` option: before any test module is imported,
one deliberately planted bug ("mutant", see mutants.py) is injected
into the app. check.py uses it to answer the question
"would your tests notice if this code broke?".

Your own fixtures go in exercises/conftest.py, not here.
"""

from __future__ import annotations

import pytest


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--mutant",
        action="store",
        default=None,
        metavar="NAME",
        help="inject a planted bug from mutants.py before running the tests",
    )


def pytest_configure(config: pytest.Config) -> None:
    mutant_name = config.getoption("--mutant")
    if not mutant_name:
        return
    from mutants import MUTANTS

    if mutant_name not in MUTANTS:
        raise pytest.UsageError(f"Unknown mutant {mutant_name!r}. Known: {sorted(MUTANTS)}")
    MUTANTS[mutant_name].apply()


def pytest_report_header(config: pytest.Config) -> str | None:
    mutant_name = config.getoption("--mutant")
    return f"!!! MUTANT INJECTED: {mutant_name}" if mutant_name else None
