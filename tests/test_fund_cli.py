import hashlib
import json
import os
import tempfile

import pytest
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from finance_team.fund_research.cli import main
from finance_team.fund_research.report import write_run

FIXTURE = Path(__file__).parent / "fixtures" / "snapshot.json"


@pytest.mark.usefixtures("station_test_temporary_directory")
class CliTests(unittest.TestCase):
    def run_cli(self, workspace, name, *args):
        return main(["--input", str(FIXTURE), "--workspace", str(workspace), "--run-name", name, *args])

    def test_reproducible_hashes_and_exact_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            self.assertEqual(self.run_cli(workspace, "first"), 0)
            self.assertEqual(self.run_cli(workspace, "second", "--horizon", "512"), 0)
            first, second = workspace / "first", workspace / "second"
            self.assertEqual((first / "report.json").read_bytes(), (second / "report.json").read_bytes())
            self.assertEqual((first / "manifest.json").read_bytes(), (second / "manifest.json").read_bytes())
            report_bytes = (first / "report.json").read_bytes()
            report = json.loads(report_bytes); manifest = json.loads((first / "manifest.json").read_bytes())
            self.assertEqual(set(report), {"schema_version", "asset_id", "as_of", "source", "price_unit", "currency", "analysis", "forecast", "limitations", "review_status"})
            self.assertEqual(report["review_status"], "needs_review")
            self.assertEqual(set(report["analysis"]), {"schema_version", "asset_id", "as_of", "return_value", "return_unit", "return_observations", "risk_status", "warnings", "rule_based", "is_synthetic", "mandate_status", "portfolio_compliance"})
            self.assertEqual(report["analysis"]["return_observations"], {
                "previous": {"close_time": "2026-11-07T10:00:00Z", "available_at": "2026-11-07T10:00:00Z"},
                "latest": {"close_time": "2026-11-07T11:00:00Z", "available_at": "2026-11-07T11:00:00Z"},
            })
            self.assertEqual(report["analysis"]["portfolio_compliance"], "UNKNOWN")
            self.assertEqual(report["forecast"], {"status": "unavailable", "reason": "forecast adapter not configured"})
            self.assertEqual(set(manifest), {"schema_version", "algorithm_version", "as_of", "input_sha256", "report_sha256"})
            self.assertEqual(manifest["report_sha256"], hashlib.sha256(report_bytes).hexdigest())
            self.assertEqual(manifest["input_sha256"], hashlib.sha256(FIXTURE.read_bytes()).hexdigest())

    def test_existing_target_and_invalid_names(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory); target = workspace / "taken"; target.mkdir()
            marker = target / "marker"; marker.write_text("untouched")
            self.assertEqual(self.run_cli(workspace, "taken"), 3)
            self.assertEqual(marker.read_text(), "untouched")
            for name in ("../escape", "NUL", "COM1", "LPT2", "trailing.", "bad:name", "a b", ""):
                with self.subTest(name=name): self.assertEqual(self.run_cli(workspace, name), 2)
            self.assertEqual(sorted(p.name for p in workspace.iterdir()), ["taken"])

    def test_bad_args_never_echo(self):
        import contextlib
        import io
        for args in (["--horizon", "sentinel-secret-input"], ["--unknown", "sentinel-secret-input"], ["--horizon", "513"], ["--horizon", "0"]):
            with self.subTest(args=args), tempfile.TemporaryDirectory() as directory:
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr): code = self.run_cli(Path(directory), "job", *args)
                self.assertEqual(code, 2)
                self.assertNotIn("sentinel-secret-input", stderr.getvalue())
                self.assertEqual(list(Path(directory).iterdir()), [])

    def test_workspace_remote_reparse_and_inside_source(self):
        import ctypes
        with patch.object(ctypes.windll.kernel32, "GetDriveTypeW", return_value=4), patch("finance_team.fund_research.report.os.lstat") as metadata:
            with self.assertRaises(ValueError): write_run(Path(r"N:\workspace"), "job", {}, "a" * 64)
            metadata.assert_not_called()
        with self.assertRaises(ValueError): write_run(Path(__file__).parent, "job", {}, "a" * 64)
        with self.assertRaises(ValueError): write_run(Path(r"\\server\share"), "job", {}, "a" * 64)

    def test_concurrent_destination_one_winner(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            with ThreadPoolExecutor(max_workers=2) as pool:
                codes = list(pool.map(lambda _: self.run_cli(workspace, "same"), range(2)))
            self.assertEqual(sorted(codes), [0, 3])
            self.assertEqual([p.name for p in workspace.iterdir()], ["same"])

    def test_failed_publish_cleans_staging(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            with patch("finance_team.fund_research.report.os.rename", side_effect=OSError("private-path")):
                self.assertEqual(self.run_cli(workspace, "job"), 3)
            self.assertEqual(list(workspace.iterdir()), [])

    def test_invalid_input_produces_no_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); bad = root / "bad.json"; bad.write_text('{"bad":true}')
            workspace = root / "workspace"; workspace.mkdir()
            self.assertEqual(main(["--input", str(bad), "--workspace", str(workspace), "--run-name", "job"]), 2)
            self.assertEqual(list(workspace.iterdir()), [])

    def test_reparse_and_cloud_workspace_rejected_before_write(self):
        from types import SimpleNamespace
        from finance_team.fund_research import report
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            actual = report.os.lstat
            for flag in (0x400, 0x1000, 0x40000, 0x400000):
                with self.subTest(flag=flag):
                    def fake_lstat(path):
                        info = actual(path)
                        if Path(path) == workspace:
                            return SimpleNamespace(st_mode=info.st_mode, st_file_attributes=flag)
                        return info
                    with patch("finance_team.fund_research.report.os.lstat", side_effect=fake_lstat), patch("finance_team.fund_research.report.tempfile.mkdtemp") as make:
                        self.assertEqual(self.run_cli(workspace, "job"), 2)
                        make.assert_not_called()
            self.assertEqual(list(workspace.iterdir()), [])

    def test_mid_write_failure_no_published_or_staging(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            with patch("pathlib.Path.write_bytes", side_effect=OSError("sentinel-private")):
                self.assertEqual(self.run_cli(workspace, "job"), 3)
            self.assertEqual(list(workspace.iterdir()), [])

    def test_subprocess_entry_point(self):
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, "-m", "finance_team.fund_research", "--input", str(FIXTURE), "--workspace", directory, "--run-name", "demo"], capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((Path(directory) / "demo" / "manifest.json").is_file())

    def test_short_path_source_alias_rejected(self):
        import ctypes
        import os
        source = Path(__file__).resolve().parent.parent
        get_short = ctypes.windll.kernel32.GetShortPathNameW
        for target in (source, source / "finance_team" / "fund_research"):
            with self.subTest(target=target.name):
                buffer = ctypes.create_unicode_buffer(32768)
                length = get_short(str(target), buffer, len(buffer))
                if not length or os.path.normcase(buffer.value) == os.path.normcase(str(target)):
                    # Filesystems without short names still exercise identity detection.
                    with tempfile.TemporaryDirectory() as directory, patch("finance_team.fund_research.report.os.path.samefile", return_value=True), patch("finance_team.fund_research.report.tempfile.mkdtemp") as stage:
                        with self.assertRaises(ValueError): write_run(Path(directory), "job", {}, "a" * 64)
                        stage.assert_not_called()
                else:
                    self.assertTrue(os.path.samefile(buffer.value, target))
                    with patch("finance_team.fund_research.report.tempfile.mkdtemp") as stage:
                        with self.assertRaises(ValueError): write_run(Path(buffer.value), "job", {}, "a" * 64)
                        stage.assert_not_called()

    def test_surrogate_rejected_safely_before_output(self):
        import contextlib
        import io
        payload = json.loads(FIXTURE.read_text(encoding="utf-8-sig"))
        payload["asset_id"] = "private-sentinel\ud800"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); source = root / "input.json"; workspace = root / "workspace"; workspace.mkdir()
            source.write_text(json.dumps(payload), encoding="utf-8")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                result = main(["--input", str(source), "--workspace", str(workspace), "--run-name", "job"])
            self.assertEqual(result, 2)
            self.assertNotIn("private-sentinel", stderr.getvalue())
            self.assertNotIn(str(root), stderr.getvalue())
            self.assertNotIn("Traceback", stderr.getvalue())
            self.assertEqual(list(workspace.iterdir()), [])

    def test_input_errors_report_safe_distinct_codes(self):
        import contextlib
        import io
        payload = json.loads(FIXTURE.read_text(encoding="utf-8-sig"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); source = root / "private-sentinel.json"; workspace = root / "workspace"; workspace.mkdir()
            for kind in ("json", "stale", "future"):
                with self.subTest(kind=kind):
                    obj = json.loads(json.dumps(payload))
                    if kind == "stale": obj["max_age_seconds"] = 0
                    if kind == "future": obj["candles"][-1]["available_at"] = "2026-11-07T13:00:00Z"
                    source.write_text("{" if kind == "json" else json.dumps(obj), encoding="utf-8")
                    stderr = io.StringIO()
                    with contextlib.redirect_stderr(stderr): code = main(["--input", str(source), "--workspace", str(workspace), "--run-name", "job"])
                    self.assertEqual(code, 2)
                    self.assertIn({"json": "json", "stale": "stale", "future": "temporal"}[kind], stderr.getvalue())
                    self.assertNotIn("private-sentinel", stderr.getvalue())
                    self.assertNotIn(str(root), stderr.getvalue())
                    self.assertEqual(list(workspace.iterdir()), [])

    def test_unsupported_platform_before_input(self):
        with patch("finance_team.fund_research.cli.sys.platform", "linux"), patch("finance_team.fund_research.cli.load_snapshot") as loader:
            self.assertEqual(main(["--input", "private-sentinel", "--workspace", "unused", "--run-name", "job"]), 2)
            loader.assert_not_called()

    def test_two_processes_same_run(self):
        import subprocess
        import sys
        import time
        script = '''import os, sys, time
from finance_team.fund_research.cli import main
open(sys.argv[4], "x").close()
limit = time.monotonic() + 15
while not os.path.exists(sys.argv[1]):
    if time.monotonic() > limit: sys.exit(99)
    time.sleep(0.01)
sys.exit(main(["--input", sys.argv[2], "--workspace", sys.argv[3], "--run-name", "same"]))
'''
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); workspace = root / "workspace"; workspace.mkdir(); gate = root / "gate"
            children = []
            try:
                ready = [root / "ready0", root / "ready1"]
                for marker in ready:
                    children.append(subprocess.Popen([sys.executable, "-c", script, str(gate), str(FIXTURE.resolve()), str(workspace), str(marker)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, shell=False))
                deadline = time.monotonic() + 15
                while not all(marker.exists() for marker in ready):
                    if time.monotonic() > deadline or any(child.poll() is not None for child in children):
                        self.fail("workers did not reach start barrier")
                    time.sleep(0.01)
                gate.write_text("go", encoding="ascii")
                outputs = [child.communicate(timeout=20) for child in children]
                self.assertEqual(sorted(child.returncode for child in children), [0, 3], outputs)
                self.assertEqual([item.name for item in workspace.iterdir()], ["same"])
                report = (workspace / "same" / "report.json").read_bytes()
                manifest = json.loads((workspace / "same" / "manifest.json").read_bytes())
                self.assertEqual(manifest["report_sha256"], hashlib.sha256(report).hexdigest())
                self.assertEqual(manifest["input_sha256"], hashlib.sha256(FIXTURE.read_bytes()).hexdigest())
            finally:
                for child in children:
                    if child.poll() is None:
                        child.kill()
                        child.communicate(timeout=5)

    def test_subst_and_unknown_dos_device_fail_before_metadata(self):
        import ctypes
        source_child = str(Path(__file__).resolve().parent.parent / "finance_team" / "fund_research")
        for target in ("\\??\\" + source_child, "\\Device\\HarddiskVolume1\\child", "\\Device\\Mup\\remote", ""):
            with self.subTest(target=target):
                def query(drive, buffer, size):
                    buffer.value = target
                    return len(target) + 1 if target else 0
                with patch.object(ctypes.windll.kernel32, "GetDriveTypeW", return_value=3), patch.object(ctypes.windll.kernel32, "QueryDosDeviceW", side_effect=query), patch("finance_team.fund_research.report.os.lstat") as metadata, patch("finance_team.fund_research.report.tempfile.mkdtemp") as stage, patch("builtins.open") as opened:
                    with self.assertRaises(ValueError): write_run(Path("V:/"), "job", {}, "a" * 64)
                    metadata.assert_not_called(); stage.assert_not_called(); opened.assert_not_called()
