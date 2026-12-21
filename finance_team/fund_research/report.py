"""Offline deterministic report and confined atomic publication on Windows."""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
from dataclasses import asdict
from pathlib import Path

from finance_team.fund_research.domain import Snapshot
from finance_team.fund_research.forecast import ForecastResult

BAD_ATTRIBUTES = 0x1000 | 0x400 | 0x40000 | 0x400000
NAME = re.compile(r"[A-Za-z0-9_-]{1,64}\Z", re.ASCII)
RESERVED = re.compile(r"(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])\Z", re.IGNORECASE)


class WorkspaceError(ValueError):
    """The requested workspace or run name is not permitted."""


class PublishError(OSError):
    """The output could not be published."""


def build_report(snapshot: Snapshot, analysis: dict, forecast: ForecastResult) -> dict:
    return {
        "schema_version": 1,
        "review_status": "needs_review",
        "asset_id": snapshot.asset_id,
        "as_of": snapshot.as_of.isoformat().replace("+00:00", "Z"),
        "source": asdict(snapshot.source),
        "price_unit": snapshot.price_unit,
        "currency": snapshot.currency,
        "analysis": analysis,
        "forecast": asdict(forecast),
        "limitations": ["Synthetic data and deterministic demonstration rules; not investment advice.", "Forecast unavailable; no model was run."],
    }


def _local_workspace(workspace: Path, run_name: str) -> Path:
    if os.name != "nt" or not isinstance(run_name, str) or not NAME.fullmatch(run_name) or RESERVED.fullmatch(run_name):
        raise WorkspaceError("Invalid workspace or run name") from None
    raw_path = os.fspath(workspace)
    if raw_path.startswith(("\\\\", "//")):
        raise WorkspaceError("Invalid workspace or run name") from None
    try:
        absolute = Path(os.path.abspath(raw_path))
        drive, tail = os.path.splitdrive(str(absolute))
        if not re.fullmatch(r"[A-Za-z]:", drive) or ":" in tail:
            raise WorkspaceError("Invalid workspace or run name") from None
        for component in absolute.parts[1:]:
            stem = component.rstrip(" .").split(".", 1)[0].upper()
            if component.endswith((" ", ".")) or stem in {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"} or re.fullmatch(r"(?:COM|LPT)[1-9¹²³]", stem):
                raise WorkspaceError("Invalid workspace or run name") from None
        if ctypes.windll.kernel32.GetDriveTypeW(str(absolute.anchor)) not in (2, 3, 5, 6):
            raise WorkspaceError("Invalid workspace or run name") from None
        target = ctypes.create_unicode_buffer(32768)
        if not ctypes.windll.kernel32.QueryDosDeviceW(drive, target, len(target)):
            raise WorkspaceError("Invalid workspace or run name") from None
        if not re.fullmatch(r"\\Device\\HarddiskVolume[0-9]+", target.value, re.IGNORECASE):
            raise WorkspaceError("Invalid workspace or run name") from None
        source = Path(__file__).absolute().parents[2]
        # Only the ignored data station may accept output inside a source checkout.
        standalone = absolute.is_relative_to(source / "workspaces") and (source / ".git").exists()
        if absolute.is_relative_to(source) and not standalone:
            raise WorkspaceError("Invalid workspace or run name") from None
        for part in (*reversed(absolute.parents), absolute):
            info = os.lstat(part)
            if not hasattr(info, "st_file_attributes") or stat.S_ISLNK(info.st_mode) or info.st_file_attributes & BAD_ATTRIBUTES:
                raise WorkspaceError("Invalid workspace or run name") from None
        if not stat.S_ISDIR(info.st_mode):
            raise WorkspaceError("Invalid workspace or run name") from None
        for part in (*reversed(absolute.parents), absolute):
            if not (standalone and part == source) and os.path.samefile(part, source):
                raise WorkspaceError("Invalid workspace or run name") from None
        return absolute
    except WorkspaceError:
        raise
    except (OSError, ValueError):
        raise WorkspaceError("Invalid workspace or run name") from None


def _serialize(value: dict) -> bytes:
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def write_run(workspace: Path, run_name: str, report: dict, input_sha256: str) -> Path:
    directory = _local_workspace(workspace, run_name)
    if not re.fullmatch(r"[0-9a-f]{64}", input_sha256):
        raise ValueError("Invalid input hash")
    report_bytes = _serialize(report)
    manifest = {"schema_version": 1, "algorithm_version": "1", "as_of": report["as_of"], "input_sha256": input_sha256, "report_sha256": hashlib.sha256(report_bytes).hexdigest()}
    manifest_bytes = _serialize(manifest)
    stage = None
    try:
        stage = Path(tempfile.mkdtemp(prefix=".research-stage-", dir=directory))
        (stage / "report.json").write_bytes(report_bytes)
        (stage / "manifest.json").write_bytes(manifest_bytes)
        target = directory / run_name
        os.rename(stage, target)
        stage = None
        return target
    except OSError:
        raise PublishError("Unable to publish output") from None
    finally:
        if stage is not None:
            try:
                shutil.rmtree(stage)
            except OSError:
                raise PublishError("Unable to clean temporary output") from None
