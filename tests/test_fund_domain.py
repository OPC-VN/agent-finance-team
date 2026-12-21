import hashlib
import json
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from finance_team.fund_research.domain import ValidationError, load_snapshot, validate_snapshot

FIXTURE = Path(__file__).parent / "fixtures" / "snapshot.json"


def raw_fixture():
    return json.loads(FIXTURE.read_text(encoding="utf-8-sig"), parse_int=Decimal, parse_float=Decimal)


class DomainTests(unittest.TestCase):
    def test_fixture_and_hash(self):
        snapshot, digest = load_snapshot(FIXTURE)
        self.assertEqual(snapshot.asset_id, "SYNTH-01")
        self.assertEqual(snapshot.candles[-1].close, Decimal("110"))
        self.assertEqual(digest, hashlib.sha256(FIXTURE.read_bytes()).hexdigest())
        with self.assertRaises((AttributeError, TypeError)):
            snapshot.asset_id = "changed"

    def assert_invalid(self, obj):
        with self.assertRaises(ValidationError) as context:
            validate_snapshot(obj)
        self.assertNotIn("sensitive-payload", str(context.exception))

    def test_closed_temporal_validation(self):
        variants = [("available_at", "2026-11-07T10:59:59Z"), ("available_at", "2026-11-07T12:01:00Z"), ("is_final", False), ("is_final", 1), ("close_time", "2026-11-07T11:00:00+07:00"), ("open_time", "2026-11-07 10:00:00Z"), ("close_time", "2026-02-30T11:00:00Z"), ("open_time", "2026-11-07T10:01:00Z")]
        for key, value in variants:
            with self.subTest(key=key, value=value):
                obj = raw_fixture(); obj["candles"][-1][key] = value
                self.assert_invalid(obj)
        obj = raw_fixture(); obj["max_age_seconds"] = Decimal("3599")
        self.assert_invalid(obj)
        validate_snapshot(raw_fixture())

    def test_invalid_numeric_and_schema(self):
        for key, value in [("close", True), ("open", Decimal("112")), ("close", Decimal("98")), ("volume", Decimal("-1")), ("close", Decimal("NaN")), ("close", Decimal("Infinity")), ("close", Decimal("1000000001")), ("close", Decimal("1.0000001")), ("close", "sensitive-payload")]:
            with self.subTest(key=key, value=str(value)):
                obj = raw_fixture(); obj["candles"][-1][key] = value
                self.assert_invalid(obj)
        for change in ("missing", "extra", "one", "source", "boolint", "overlap"):
            with self.subTest(change=change):
                obj = raw_fixture()
                if change == "missing": del obj["asset_id"]
                if change == "extra": obj["unknown"] = "value"
                if change == "one": obj["candles"] = obj["candles"][:1]
                if change == "source": obj["source"]["kind"] = "live"
                if change == "boolint": obj["interval_seconds"] = True
                if change == "overlap":
                    obj["candles"][1]["open_time"] = "2026-11-07T09:30:00Z"
                    obj["candles"][1]["close_time"] = "2026-11-07T10:30:00Z"
                self.assert_invalid(obj)

    def test_duplicate_and_malformed_json(self):
        payloads = [b'{"a": 1, "a": 2}', b'{"a": {"x": 1, "x": 2}}', b'{invalid', b'{"a": NaN}', b'[' * 14 + b']' * 14]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.json"
            for payload in payloads:
                with self.subTest(payload=payload):
                    path.write_bytes(payload)
                    with self.assertRaises(ValidationError): load_snapshot(path)

    def test_input_bounds_and_unsafe_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.json"; path.write_bytes(b" " * (1048576 + 1))
            with self.assertRaises(ValidationError): load_snapshot(path)
            with self.assertRaises(ValidationError): load_snapshot(Path(directory))
            with self.assertRaises(ValidationError): load_snapshot(Path(r"\\server\share\sample.json"))
        obj = raw_fixture(); obj["candles"] = obj["candles"] * 501
        self.assert_invalid(obj)

    def test_hash_and_parse_same_single_read(self):
        data = FIXTURE.read_bytes()
        with patch("finance_team.fund_research.domain._read_local_file", return_value=data) as read:
            snapshot, digest = load_snapshot(FIXTURE)
        self.assertEqual(read.call_count, 1)
        self.assertEqual(snapshot.candles[-1].close, Decimal("110"))
        self.assertEqual(digest, hashlib.sha256(data).hexdigest())

    def test_read_once_after_file_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.json"
            original = FIXTURE.read_bytes()
            path.write_bytes(original)
            from finance_team.fund_research import domain
            actual_read = domain._read_local_file
            def read_then_mutate(input_path):
                data = actual_read(input_path)
                input_path.write_bytes(b"{}")
                return data
            with patch("finance_team.fund_research.domain._read_local_file", side_effect=read_then_mutate):
                snapshot, digest = load_snapshot(path)
            self.assertEqual(snapshot.candles[-1].close, Decimal("110"))
            self.assertEqual(digest, hashlib.sha256(original).hexdigest())

    def test_refuses_reparse_and_offline_before_open(self):
        from types import SimpleNamespace
        from finance_team.fund_research import domain
        original_lstat = domain.os.lstat
        for flag in (0x400, 0x1000, 0x40000, 0x400000):
            with self.subTest(flag=flag):
                def fake_lstat(path):
                    result = original_lstat(path)
                    if Path(path) == FIXTURE.resolve():
                        return SimpleNamespace(st_mode=result.st_mode, st_file_attributes=flag)
                    return result
                with patch("finance_team.fund_research.domain.os.lstat", side_effect=fake_lstat), patch("builtins.open") as opened:
                    with self.assertRaises(ValidationError):
                        load_snapshot(FIXTURE.resolve())
                    opened.assert_not_called()

    def test_mapped_drive_rejected_before_metadata(self):
        import ctypes
        with patch.object(ctypes.windll.kernel32, "GetDriveTypeW", return_value=4), \
             patch("finance_team.fund_research.domain.os.lstat") as metadata, \
             patch("builtins.open") as opened:
            with self.assertRaises(ValidationError):
                load_snapshot(Path(r"N:\share-input.json"))
            metadata.assert_not_called()
            opened.assert_not_called()

    def test_windows_device_and_ads_rejected_before_metadata(self):
        names = [r"C:\temp\plain.json:test", r"C:\temp\CON", r"\\?\C:\file.json", r"\\server\share\file.json"]
        for name in names:
            with self.subTest(name=name), patch("finance_team.fund_research.domain.os.lstat") as metadata:
                with self.assertRaises(ValidationError):
                    load_snapshot(Path(name))
                metadata.assert_not_called()

    def test_decimal_context_and_bounds(self):
        from decimal import localcontext
        obj = raw_fixture()
        with localcontext() as context:
            context.prec = 4
            obj["candles"][-1]["volume"] = Decimal("1000000001")
            self.assert_invalid(obj)
            obj["candles"][-1]["volume"] = Decimal("1000000000")
            validate_snapshot(obj)
            obj["candles"][-1]["volume"] = Decimal("0e10")
            validate_snapshot(obj)

    def test_size_and_traceback_are_safe(self):
        import traceback
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sentinel_private_filename.json"
            path.write_bytes(b" " * (1048576 + 1))
            with self.assertRaises(ValidationError) as caught:
                load_snapshot(path)
            self.assertEqual(caught.exception.code, "size")
            path.unlink()
            try:
                load_snapshot(path)
            except ValidationError as error:
                self.assertNotIn("sentinel_private_filename", "".join(traceback.format_exception(error)))
            else:
                self.fail("missing path accepted")

    def test_strict_guards_codes_against_valid_fixture(self):
        original = FIXTURE.read_bytes()
        payloads = [
            (original.replace(b'"id":"synthetic-fixture"', b'"id":"synthetic-fixture","id":"other"'), "duplicate"),
            (original.replace(b'"volume":0', b'"volume":NaN'), "number"),
            (original.replace(b'"source":{', b'"nest":' + b'[' * 13 + b'0' + b']' * 13 + b',"source":{'), "depth"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.json"
            for payload, code in payloads:
                with self.subTest(code=code):
                    self.assertNotEqual(payload, original)
                    path.write_bytes(payload)
                    with self.assertRaises(ValidationError) as caught:
                        load_snapshot(path)
                    self.assertEqual(caught.exception.code, code)

    def test_zero_scale_limits(self):
        obj = raw_fixture()
        for value in (Decimal("0e-7"), Decimal("0.0000000"), Decimal("0e-999")):
            with self.subTest(value=value):
                obj["candles"][-1]["volume"] = value
                with self.assertRaises(ValidationError) as caught:
                    validate_snapshot(obj)
                self.assertEqual(caught.exception.code, "number_range")
        for value in (Decimal("0e10"), Decimal("-0.000000")):
            with self.subTest(value=value):
                obj["candles"][-1]["volume"] = value
                self.assertEqual(validate_snapshot(obj).candles[-1].volume, Decimal(0))

    def test_nan_in_source_rejected_by_decoder(self):
        original = FIXTURE.read_bytes()
        payload = original.replace(b'"kind":"synthetic"', b'"kind":NaN')
        self.assertNotEqual(payload, original)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            path.write_bytes(payload)
            with self.assertRaises(ValidationError) as caught:
                load_snapshot(path)
            self.assertEqual(caught.exception.code, "number")

    def test_lone_surrogates_rejected_but_unicode_valid(self):
        for field in ("asset_id", "venue", "currency", "price_unit"):
            with self.subTest(field=field):
                obj = raw_fixture(); obj[field] = "private\ud800"
                with self.assertRaises(ValidationError) as caught: validate_snapshot(obj)
                self.assertEqual(caught.exception.code, "text")
        for field in ("source", "session"):
            with self.subTest(field=field):
                obj = raw_fixture()
                if field == "source": obj["source"]["id"] = "private\udfff"
                else: obj["candles"][0]["session_id"] = "private\ud800"
                with self.assertRaises(ValidationError) as caught: validate_snapshot(obj)
                self.assertEqual(caught.exception.code, "text")
        obj = raw_fixture(); obj["asset_id"] = "Tổng hợp 🟢"
        self.assertEqual(validate_snapshot(obj).asset_id, "Tổng hợp 🟢")
