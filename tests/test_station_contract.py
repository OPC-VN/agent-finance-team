import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from textwrap import dedent

import pytest


REPO = Path(__file__).resolve().parents[1]
REPO_KEY = "agent-finance-team"
STATION_ENV = "WS_AGENT_FINANCE_TEAM"
LEGACY_ENVS = ("WS_AGENT_FINANCE_LEGAL_TEAM", "WS_AGENT_INVESTING_TEAM")
AREA_ID = "finance_workspace"
INVESTMENT = "08_INVESTMENT_FUNDING"
SLOTS = {
    "financial_model": "04_FINANCIAL_MODEL",
    "financial_planning": "05_FINANCIAL_PLANNING",
    "financial_reports": "06_FINANCIAL_REPORTS",
    "financial_risk": "07_FINANCIAL_RISK",
    "cap_table": f"{INVESTMENT}/Cap_Table",
    "pitch_financials": f"{INVESTMENT}/Investor_Pitch_Financials",
    "loans": f"{INVESTMENT}/Bank_Loans",
    "metrics": f"{INVESTMENT}/offline-price-metrics",
    "meetings": "99_MEETING_NOTES",
    "uat": ".station/uat",
    "state": ".station",
}


def copy_resolver(repo):
    (repo / "scripts").mkdir(parents=True)
    shutil.copyfile(REPO / "scripts/station_resolve.py", repo / "scripts/station_resolve.py")
    shutil.copyfile(REPO / "workspace.station.json", repo / "workspace.station.json")


@pytest.fixture
def checkout(scratch):
    repo = scratch / "checkout"
    copy_resolver(repo)
    (repo / ".git").mkdir()
    return repo


def run_station(repo, *args, env=None):
    child_env = {name: os.environ[name] for name in ("SYSTEMROOT", "WINDIR") if name in os.environ}
    child_env.update(PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run(
        [sys.executable, str(repo / "scripts/station_resolve.py"), *args],
        cwd=repo, env=child_env | (env or {}), capture_output=True, encoding="utf-8",
        check=False, timeout=40,
    )


def assert_station_path(result, path):
    assert result.returncode == 0, result.stderr
    assert Path(result.stdout.strip()) == path


def assert_all_slots(repo, station, env=None):
    for slot, relative in SLOTS.items():
        target = station / relative
        assert_station_path(run_station(repo, "slot", slot, "--ensure", env=env), target)
        assert target.is_dir()
    target = station / "_PROJECTS/demo-client" / SLOTS["financial_reports"]
    result = run_station(repo, "slot", "financial_reports", "--client", "demo-client", "--ensure", env=env)
    assert_station_path(result, target)
    assert target.is_dir()


def test_manifest_v2(checkout):
    manifest = json.loads((checkout / "workspace.station.json").read_text(encoding="utf-8"))
    assert manifest["version"] == 2
    assert manifest["repo_key"] == REPO_KEY
    assert manifest["station_env"] == STATION_ENV
    assert manifest["area_id"] == AREA_ID
    assert manifest["station_kind"] == "department"
    assert manifest["clients"] is True
    assert manifest["legacy_envs"] == list(LEGACY_ENVS)
    assert manifest["slots"] == {slot: {"path": path} for slot, path in SLOTS.items()}
    assert sorted(manifest["standalone_scaffold"]) == sorted(SLOTS.values())


def test_standalone_manifest_and_slots(checkout):
    station = checkout / "workspaces"
    assert_station_path(run_station(checkout, "root"), station)
    assert not station.exists()
    assert_station_path(run_station(checkout, "init"), station)
    assert_all_slots(checkout, station)


def test_standalone_defaults_and_scaffold(checkout):
    station = checkout / "workspaces"
    assert_station_path(run_station(checkout, "init"), station)
    assert {path.relative_to(station).as_posix() for path in station.rglob("*") if path.is_dir()} == (
        set(SLOTS.values()) | {INVESTMENT}
    )
    assert_station_path(run_station(checkout, "slot", "metrics"), station / SLOTS["metrics"])


def test_copy_without_git_uses_station_variable(scratch):
    checkout = scratch / "copy"
    copy_resolver(checkout)
    station = scratch / "env-station"
    env = {STATION_ENV: str(station)}
    assert_station_path(run_station(checkout, "init", env=env), station)
    assert (station / SLOTS["metrics"]).is_dir()
    assert not (checkout / "workspaces").exists()


@pytest.mark.parametrize("legacy_env", LEGACY_ENVS)
def test_existing_legacy_station_variable_is_used(checkout, scratch, legacy_env):
    station = scratch / "legacy-station"
    station.mkdir()
    result = run_station(checkout, "root", env={legacy_env: str(station)})
    assert_station_path(result, station)
    assert legacy_env in result.stderr
    assert STATION_ENV in result.stderr
    assert not (checkout / "workspaces").exists()


def git_ignore(scratch, path):
    git = shutil.which("git")
    if git is None:
        pytest.skip("Git is unavailable")
    empty_config = scratch / "empty-git-config"
    empty_config.touch()
    return subprocess.run(
        [git, "-c", f"core.excludesFile={empty_config}", "check-ignore", "-q", "--no-index", path],
        cwd=REPO, env=os.environ | {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": str(empty_config)},
        capture_output=True, text=True, check=False, timeout=10,
    )


def test_git_ignores_standalone_workspace(scratch):
    for path in ("workspaces/06_FINANCIAL_REPORTS/summary.md", "workspaces/.station/x.md", ".tmp/test-mapping.md"):
        result = git_ignore(scratch, path)
        assert result.returncode == 0, result.stderr


def test_workspace_files_and_nested_manifests_are_ignored(scratch):
    for path, code in (
        (f"workspaces/{SLOTS['cap_table']}/sample.pdf", 0),
        ("workspace.station.json", 1),
        ("finance_team/fund_research/workspace.station.json", 0),
    ):
        result = git_ignore(scratch, path)
        assert result.returncode == code, result.stderr


@pytest.fixture
def shared_station(scratch):
    opcos = scratch / "opcos"
    workspaces = opcos / "workspaces"
    shared = opcos / "system/operations/lib/ws_resolve.py"
    shared.parent.mkdir(parents=True)
    # Test the handoff contract using a synthetic workspace map.
    shared.write_text(dedent(f"""\
        import argparse
        import json
        import os
        from pathlib import Path

        parser = argparse.ArgumentParser()
        parser.add_argument('command', choices=('station', 'slot'))
        parser.add_argument('repo', choices=({REPO_KEY!r},))
        parser.add_argument('slot', nargs='?')
        parser.add_argument('--manifest', type=Path, required=True)
        parser.add_argument('--path-only', action='store_true')
        parser.add_argument('--client')
        args = parser.parse_args()
        manifest = json.loads(args.manifest.read_text(encoding='utf-8'))
        assert manifest['area_id'] == {AREA_ID!r}
        station = Path(os.environ['OPCOS_WORKSPACES']) / '07_FINANCE'
        if args.command == 'slot':
            assert args.path_only
            relative = manifest['slots'][args.slot]['path']
            if relative == '09_GUEST':
                parser.exit(2, 'WS_SLOT_GUEST_FENCE: guest slot\\n')
            if args.client:
                station = station / '_PROJECTS' / args.client
            station = station / relative
        print(station)
        """), encoding="utf-8")
    return workspaces / "07_FINANCE", {"OPCOS_ROOT": str(opcos), "OPCOS_WORKSPACES": str(workspaces)}


def test_opcos_manifest_and_slots(checkout, shared_station):
    station, env = shared_station
    assert_station_path(run_station(checkout, "root", env=env), station)
    assert_all_slots(checkout, station, env)
    assert not (checkout / "workspaces").exists()


def test_opcos_delegates_to_investment_slots(checkout, shared_station):
    station, env = shared_station
    for slot in ("cap_table", "pitch_financials", "loans", "metrics"):
        target = station / SLOTS[slot]
        target.mkdir(parents=True)
        assert_station_path(run_station(checkout, "slot", slot, env=env), target)
    assert not (checkout / "workspaces").exists()


def test_opcos_propagates_owner_slot_guest_fence(checkout, shared_station):
    station, env = shared_station
    manifest_path = checkout / "workspace.station.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["slots"]["guest_group"] = {"path": "09_GUEST"}
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    result = run_station(checkout, "slot", "guest_group", "--ensure", env=env)
    assert (result.returncode, result.stdout) == (2, "")
    assert result.stderr.startswith("WS_SLOT_GUEST_FENCE:")
    assert not (station / "09_GUEST").exists()


def test_investment_slot_cannot_follow_junction_outside_station(checkout, scratch):
    station = scratch / "station"
    junction = station / SLOTS["cap_table"]
    junction.parent.mkdir(parents=True)
    outside = scratch / "outside"
    outside.mkdir()
    if os.name == "nt":
        import _winapi

        _winapi.CreateJunction(str(outside), str(junction))
        remove_link = junction.rmdir
    else:
        junction.symlink_to(outside, target_is_directory=True)
        remove_link = junction.unlink
    try:
        assert junction.resolve(strict=True) == outside
        (station / "station.json").write_text(
            json.dumps({"slots": {"loans": {"path": f"{SLOTS['cap_table']}/reports"}}}),
            encoding="utf-8",
        )
        for slot in ("cap_table", "loans"):
            result = run_station(checkout, "slot", slot, "--ensure", "--station", str(station))
            assert (result.returncode, result.stdout) == (2, "")
            assert result.stderr.startswith("WS_SLOT_OUTSIDE_STATION:")
        assert not list(outside.iterdir())
    finally:
        remove_link()
