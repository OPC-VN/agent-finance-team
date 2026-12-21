import re
import tomllib
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


def test_install_page_matches_latest_changelog_version():
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    install = ROOT / "docs/install/index.html"
    changelog = ROOT / "CHANGELOG.md"
    if not install.is_file() and not changelog.is_file():
        pytest.skip("The install page and changelog belong to the public documentation deliverable")
    latest = re.search(r"^## (\d+\.\d+\.\d+)\s*$", changelog.read_text(encoding="utf-8"), re.MULTILINE)
    assert latest is not None
    assert latest[1] == metadata["version"]
    page = install.read_text(encoding="utf-8")
    versions = re.findall(r"(?:Agent Finance Team |[Bb]ản |agent-finance-team-)(\d+\.\d+\.\d+)", page)
    assert set(versions) == {metadata["version"]}
