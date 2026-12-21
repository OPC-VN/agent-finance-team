import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import pytest

from finance_team.offline_price_metrics.__main__ import main
from tests.test_price_metrics import FIXTURE, snapshot_data


REPORT = "price-metrics.json"
MANIFEST = "price-metrics.manifest.json"
REPO = Path(__file__).resolve().parent.parent


@pytest.mark.usefixtures("station_test_temporary_directory")
@unittest.skipUnless(sys.platform == "win32", "Publisher supports Windows only")
class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.workspace = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def arguments(self, *, source: Path = FIXTURE, run: str = "sample") -> list[str]:
        return ["--input", str(source), "--workspace", str(self.workspace), "--run-name", run]

    def invoke(self, arguments: list[str]) -> tuple[int, str, str]:
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(arguments)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_cli_rejects_invalid_snapshots(self) -> None:
        source = self.workspace / "input.json"
        for case, code in (("short", "candles"), ("missing", "schema"), ("provisional", "temporal"),
                           ("late", "temporal"), ("real_source", "source")):
            with self.subTest(case=case):
                data = snapshot_data()
                if case == "short":
                    data["candles"] = data["candles"][:1]
                elif case == "missing":
                    del data["candles"][0]["close"]
                elif case == "provisional":
                    data["candles"][0]["is_final"] = False
                elif case == "late":
                    data["candles"][-1]["available_at"] = "2026-12-10T08:06:00Z"
                else:
                    data["source"]["kind"] = "market"
                source.write_text(json.dumps(data), encoding="utf-8")
                self.assertEqual(self.invoke(self.arguments(source=source)), (2, "", f"Invalid input: {code}\n"))
                self.assertEqual(set(self.workspace.iterdir()), {source})

    def test_atomic_manifest_and_replay(self) -> None:
        for run in ("first", "second"):
            self.assertEqual(self.invoke(self.arguments(run=run)), (0, "", ""))
            self.assertEqual({path.name for path in (self.workspace / run).iterdir()}, {REPORT, MANIFEST})
        first, second = self.workspace / "first", self.workspace / "second"
        report_bytes = (first / REPORT).read_bytes()
        manifest_bytes = (first / MANIFEST).read_bytes()
        self.assertEqual(report_bytes, (second / REPORT).read_bytes())
        self.assertEqual(manifest_bytes, (second / MANIFEST).read_bytes())
        manifest = json.loads(manifest_bytes)
        self.assertEqual(manifest, {
            "schema": "investing.price_metrics.manifest", "schema_version": 1,
            "algorithm_version": "1", "report_file": REPORT,
            "input_sha256": hashlib.sha256(FIXTURE.read_bytes()).hexdigest(),
            "report_sha256": hashlib.sha256(report_bytes).hexdigest(),
        })
        altered = report_bytes.replace(b'"value":"0.1"', b'"value":"0.2"', 1)
        self.assertNotEqual(hashlib.sha256(altered).hexdigest(), manifest["report_sha256"])
        report = json.loads(report_bytes)
        self.assertEqual(set(report), {"schema", "schema_version", "asset_id", "venue", "currency", "price_unit",
                                      "as_of", "source", "price_basis", "review_status", "coverage", "metrics",
                                      "limitations"})
        self.assertEqual(report["schema"], "investing.price_metrics.report")
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["source"], {"id": "SYNTHETIC-PRICE-METRICS-V1", "kind": "synthetic"})
        self.assertEqual(report["review_status"], "needs_review")
        self.assertEqual(report["price_basis"], "as_provided")
        self.assertEqual(report["as_of"], "2026-12-10T08:05:00Z")
        self.assertEqual(report["limitations"], ["SYNTHETIC_ONLY", "CLOSE_PRICE_AS_PROVIDED",
                                                  "EXCHANGE_CALENDAR_NOT_VALIDATED"])
        for value, encoded in ((report, report_bytes), (manifest, manifest_bytes)):
            canonical = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n"
            self.assertEqual(encoded, canonical.encode("utf-8"))

    def test_output_conflict_leaves_existing_directory_intact(self) -> None:
        target = self.workspace / "sample"
        target.mkdir()
        marker = target / "existing.txt"
        marker.write_bytes(b"untouched")
        self.assertEqual(self.invoke(self.arguments()), (3, "", "Unable to publish output: write\n"))
        self.assertEqual(marker.read_bytes(), b"untouched")
        self.assertEqual(list(target.iterdir()), [marker])
        self.assertEqual(list(self.workspace.iterdir()), [target])

    def test_two_processes_with_same_name_publish_one_complete_pair(self) -> None:
        command = [sys.executable, "-B", "-m", "finance_team.offline_price_metrics", *self.arguments()]
        with subprocess.Popen(command, cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as first:
            with subprocess.Popen(command, cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as second:
                first_output = first.communicate(timeout=15)
                second_output = second.communicate(timeout=15)
        self.assertCountEqual([(first.returncode, *first_output), (second.returncode, *second_output)],
                              [(0, "", ""), (3, "", "Unable to publish output: write\n")])
        target = self.workspace / "sample"
        self.assertEqual(list(self.workspace.iterdir()), [target])
        self.assertEqual({path.name for path in target.iterdir()}, {REPORT, MANIFEST})
        manifest = json.loads((target / MANIFEST).read_bytes())
        self.assertEqual(hashlib.sha256((target / REPORT).read_bytes()).hexdigest(), manifest["report_sha256"])

    def test_cleanup_on_second_write_failure(self) -> None:
        write_bytes = Path.write_bytes

        def fail_on_manifest(path: Path, content: bytes) -> int:
            if path.name == MANIFEST:
                raise OSError("injected failure writing manifest")
            return write_bytes(path, content)

        with patch.object(Path, "write_bytes", fail_on_manifest):
            self.assertEqual(self.invoke(self.arguments()), (3, "", "Unable to publish output: write\n"))
        self.assertEqual(list(self.workspace.iterdir()), [])

    def test_rejects_bad_workspace_or_run_name(self) -> None:
        for workspace, run in ((REPO, "sample"), (self.workspace / "missing", "sample"),
                               (self.workspace, "../nested"), (self.workspace, "NUL")):
            with self.subTest(workspace=workspace, run=run):
                arguments = ["--input", str(FIXTURE), "--workspace", str(workspace), "--run-name", run]
                self.assertEqual(self.invoke(arguments), (2, "", "Invalid input: workspace\n"))
        self.assertEqual(list(self.workspace.iterdir()), [])

    def test_forecast_arguments_are_rejected(self) -> None:
        self.assertEqual(self.invoke([*self.arguments(), "--forecast-backend", "kronos-mini"]),
                         (2, "", "Invalid input: arguments\n"))
        self.assertEqual(list(self.workspace.iterdir()), [])


class PlatformTests(unittest.TestCase):
    def test_refuses_to_publish_on_other_platforms(self) -> None:
        with patch.object(sys, "platform", "linux"), redirect_stderr(StringIO()) as stderr:
            code = main(["--input", str(FIXTURE), "--workspace", os.curdir, "--run-name", "demo"])
        self.assertEqual((code, stderr.getvalue()), (2, "Invalid input: platform\n"))

    def test_module_help_requires_no_input(self) -> None:
        result = subprocess.run([sys.executable, "-B", "-m", "finance_team.offline_price_metrics", "--help"],
                                cwd=REPO, capture_output=True, text=True, check=False, timeout=15)
        self.assertEqual(result.returncode, 0)
        self.assertIn("--run-name", result.stdout)
        self.assertIn("Git-ignored workspaces/", " ".join(result.stdout.split()))
        self.assertEqual(result.stderr, "")
