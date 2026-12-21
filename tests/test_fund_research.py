import unittest
import json
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal, localcontext
from pathlib import Path

from finance_team.fund_research.domain import load_snapshot, validate_snapshot
from finance_team.fund_research.research import analyze

FIXTURE = Path(__file__).parent / "fixtures" / "snapshot.json"


def snapshot_with(previous, last, first_volume="10", last_volume="10"):
    raw = json.loads(FIXTURE.read_text(encoding="utf-8-sig"), parse_int=Decimal, parse_float=Decimal)
    for candle, close, volume in zip(raw["candles"], (previous, last), (first_volume, last_volume)):
        for name in ("open", "high", "low", "close"):
            candle[name] = Decimal(close)
        candle["volume"] = Decimal(volume)
    return validate_snapshot(raw)


class ResearchTests(unittest.TestCase):
    def test_hand_calculated_and_exact_schema(self):
        snapshot, _ = load_snapshot(FIXTURE)
        result = analyze(snapshot)
        self.assertEqual(set(result), {"schema_version", "asset_id", "as_of", "return_value", "return_unit", "return_observations", "risk_status", "warnings", "rule_based", "is_synthetic", "mandate_status", "portfolio_compliance"})
        self.assertEqual(result["return_value"], "0.1")
        self.assertEqual(result["risk_status"], "BREACH")
        self.assertEqual(result["warnings"], ["ZERO_VOLUME"])
        self.assertEqual(result["return_unit"], "fraction")
        self.assertIs(result["rule_based"], True)
        self.assertIs(result["is_synthetic"], True)
        self.assertEqual(result["mandate_status"], "REVIEW_REQUIRED")
        self.assertEqual(result["portfolio_compliance"], "UNKNOWN")
        self.assertEqual(result["asset_id"], snapshot.asset_id)
        self.assertEqual(result["as_of"], "2026-11-07T12:00:00Z")

    def test_observation_and_availability_times_are_distinct(self):
        snapshot, _ = load_snapshot(FIXTURE)
        previous, latest = snapshot.candles
        previous = replace(previous, available_at=previous.close_time + timedelta(minutes=1))
        latest = replace(latest, available_at=latest.close_time + timedelta(minutes=2))
        result = analyze(replace(snapshot, candles=(previous, latest)))
        self.assertEqual(result["return_observations"], {
            "previous": {"close_time": "2026-11-07T10:00:00Z", "available_at": "2026-11-07T10:01:00Z"},
            "latest": {"close_time": "2026-11-07T11:00:00Z", "available_at": "2026-11-07T11:02:00Z"},
        })

    def test_thresholds_and_ambient_precision(self):
        cases = [("0.60", "0.63", "WITHIN_DEMO_THRESHOLD"), ("0.60", "0.57", "WITHIN_DEMO_THRESHOLD"), ("0.60", "0.630001", "BREACH"), ("0.60", "0.569999", "BREACH"), ("0.60", "0.629999", "WITHIN_DEMO_THRESHOLD"), ("0.60", "0.570001", "WITHIN_DEMO_THRESHOLD")]
        with localcontext() as ctx:
            ctx.prec = 4
            for previous, last, expected in cases:
                with self.subTest(previous=previous, last=last):
                    self.assertEqual(analyze(snapshot_with(previous, last))["risk_status"], expected)

    def test_zero_volumes_and_canonical_return(self):
        for first, last, warnings in [("0", "1", ["ZERO_VOLUME"]), ("1", "0", ["ZERO_VOLUME"]), ("0", "0", ["ZERO_VOLUME"]), ("1", "1", [])]:
            with self.subTest(first=first, last=last):
                result = analyze(snapshot_with("100", "100", first, last))
                self.assertEqual(result["warnings"], warnings)
                self.assertEqual(result["return_value"], "0")

    def test_large_ratio_is_bounded_and_canonical(self):
        result = analyze(snapshot_with("0.000001", "1000000000"))
        self.assertEqual(result["return_value"], "999999999999999")
        self.assertEqual(result["risk_status"], "BREACH")

    def test_half_even_rounding_and_near_zero(self):
        with localcontext() as ctx:
            ctx.prec = 4
            self.assertEqual(analyze(snapshot_with("7", "10"))["return_value"], "0.428571428571")
            self.assertEqual(analyze(snapshot_with("8192", "8193"))["return_value"], "0.000122070312")
            self.assertEqual(analyze(snapshot_with("8192", "8195"))["return_value"], "0.000366210938")


    def test_exact_breach_before_display_rounding(self):
        snapshot = snapshot_with("400000.000019", "420000.000020")
        result = analyze(snapshot)
        self.assertEqual(result["return_value"], "0.05")
        self.assertEqual(result["risk_status"], "BREACH")
