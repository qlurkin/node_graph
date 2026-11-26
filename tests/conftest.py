"""Pytest configuration: the ``--update-snapshots`` option."""

from __future__ import annotations

import pytest


def pytest_addoption(parser: pytest.Parser) -> None:
    """Register the command line options."""
    parser.addoption(
        "--update-snapshots",
        action="store_true",
        help="Rewrite the reference SVGs of tests/snapshots instead of comparing to them.",
    )


@pytest.fixture
def update_snapshots(request: pytest.FixtureRequest) -> bool:
    """Whether the reference SVGs must be rewritten."""
    return bool(request.config.getoption("--update-snapshots"))
