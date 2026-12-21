import dataclasses
import unittest

from finance_team.fund_research.domain import ValidationError
from finance_team.fund_research.forecast import ForecastRequest, forecast


class ForecastTests(unittest.TestCase):
    def test_unavailable_has_only_status_and_reason(self):
        for horizon in (1, 512):
            with self.subTest(horizon=horizon):
                result = forecast(ForecastRequest("SYNTH-01", "2026-11-07T12:00:00Z", horizon))
                self.assertEqual(dataclasses.asdict(result), {"status": "unavailable", "reason": "forecast adapter not configured"})

    def test_horizon_rejects_non_exact_int_and_out_of_bounds(self):
        for horizon in (0, 513, True, False, 1.0, "1", None):
            with self.subTest(horizon=horizon):
                with self.assertRaises(ValidationError):
                    ForecastRequest("SYNTH-01", "2026-11-07T12:00:00Z", horizon)

    def test_invalid_asset_and_time(self):
        for asset, as_of in [("", "2026-11-07T12:00:00Z"), ("   ", "2026-11-07T12:00:00Z"), (1, "2026-11-07T12:00:00Z"), ("X", "2026-11-07 12:00:00Z"), ("X", "2026-11-07T12:00:00+07:00"), ("X", "2026-02-30T12:00:00Z")]:
            with self.subTest(asset=asset, as_of=as_of):
                with self.assertRaises(ValidationError): ForecastRequest(asset, as_of, 1)
        result = forecast(ForecastRequest("X", "2026-11-07T12:00:00+00:00", 1))
        self.assertEqual(result.status, "unavailable")
