"""Publish a report and its manifest in one Windows directory rename."""

import hashlib
import os
import re
import tempfile
from pathlib import Path

from finance_team.fund_research.report import PublishError, _local_workspace, _serialize


REPORT_NAME = "price-metrics.json"
MANIFEST_NAME = "price-metrics.manifest.json"


def write_metrics_run(workspace: Path, run_name: str, report: dict, input_sha256: str) -> Path:
    directory = _local_workspace(workspace, run_name)
    if not re.fullmatch(r"[0-9a-f]{64}", input_sha256):
        raise ValueError("Invalid input hash")
    report_bytes = _serialize(report)
    manifest = {
        "schema": "investing.price_metrics.manifest",
        "schema_version": 1,
        "algorithm_version": "1",
        "report_file": REPORT_NAME,
        "input_sha256": input_sha256,
        "report_sha256": hashlib.sha256(report_bytes).hexdigest(),
    }
    target = directory / run_name
    stage = None
    try:
        stage = Path(tempfile.mkdtemp(prefix=".price-metrics-stage-", dir=directory))
        (stage / REPORT_NAME).write_bytes(report_bytes)
        (stage / MANIFEST_NAME).write_bytes(_serialize(manifest))
        os.rename(stage, target)
        stage = None
    except OSError:
        raise PublishError("Unable to publish price metrics") from None
    finally:
        if stage is not None:
            try:
                (stage / REPORT_NAME).unlink(missing_ok=True)
                (stage / MANIFEST_NAME).unlink(missing_ok=True)
                stage.rmdir()
            except OSError:
                raise PublishError("Unable to clean staged price metrics") from None
    return target
