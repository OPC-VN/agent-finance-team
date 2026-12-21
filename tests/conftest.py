import os
import tempfile
from pathlib import Path

import pytest


REPO = Path(__file__).resolve().parents[1]


@pytest.fixture
def scratch():
    parent = REPO / ".tmp"
    parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="finance-test-", dir=parent) as directory:
        yield Path(directory)


@pytest.fixture(autouse=True)
def standalone_environment(monkeypatch):
    for name in tuple(os.environ):
        if name.startswith(("OPCOS_", "WS_AGENT_FINANCE_TEAM")) or name in (
            "WS_AGENT_FINANCE_LEGAL_TEAM",
            "WS_AGENT_INVESTING_TEAM",
        ):
            monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def local_test_temporary_directory(scratch, monkeypatch):
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))


@pytest.fixture
def station_test_temporary_directory(monkeypatch):
    # The investment publishers allow the ignored workspace of a source checkout.
    parent = REPO / "workspaces"
    created = not parent.exists()
    parent.mkdir(exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix="finance-test-", dir=parent) as directory:
            with monkeypatch.context() as env:
                env.setattr(tempfile, "tempdir", directory)
                yield
    finally:
        if created and not any(parent.iterdir()):
            parent.rmdir()
