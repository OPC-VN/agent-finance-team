import json
import unittest
from decimal import Context, Decimal, ROUND_UP, localcontext
from pathlib import Path

from finance_team.fund_research.domain import validate_snapshot
from finance_team.offline_price_metrics.metrics import build_metrics_report


FIXTURE = Path(__file__).parent / "fixtures" / "synthetic-price-metrics.json"


def snapshot_data() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def decimal_snapshot_data() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"), parse_int=Decimal, parse_float=Decimal)


def set_prices(data: dict, prices: tuple[int | str, ...]) -> None:
    for row, price in zip(data["candles"], prices, strict=True):
        for key in ("open", "high", "low", "close"):
            row[key] = Decimal(price)


def report_with_prices(*prices: str) -> dict:
    data = decimal_snapshot_data()
    set_prices(data, prices)
    return build_metrics_report(validate_snapshot(data))


class MetricsTests(unittest.TestCase):
    def test_period_and_drawdown(self) -> None:
        report = report_with_prices("100", "120", "90", "110")
        self.assertEqual(report["metrics"], {
            "period_price_change": {
                "value": "0.1", "unit": "fraction",
                "formula_id": "last_close_over_first_minus_one",
                "start": {"session_id": "SYNTH-1", "close_price": "100",
                          "close_time": "2026-12-07T08:00:00Z", "available_at": "2026-12-07T08:05:00Z"},
                "end": {"session_id": "SYNTH-4", "close_price": "110",
                        "close_time": "2026-12-10T08:00:00Z", "available_at": "2026-12-10T08:05:00Z"},
            },
            "max_drawdown": {
                "value": "-0.25", "unit": "fraction",
                "formula_id": "min_close_over_running_peak_minus_one",
                "start": {"session_id": "SYNTH-2", "close_price": "120",
                          "close_time": "2026-12-08T08:00:00Z", "available_at": "2026-12-08T08:05:00Z"},
                "end": {"session_id": "SYNTH-3", "close_price": "90",
                        "close_time": "2026-12-09T08:00:00Z", "available_at": "2026-12-09T08:05:00Z"},
            },
        })

    def test_drawdown_ties_choose_nearest_peak_and_earliest_trough(self) -> None:
        data = decimal_snapshot_data()
        data["candles"].append({**data["candles"][-1], "session_id": "SYNTH-5",
                              "open_time": "2026-12-11T07:00:00Z", "close_time": "2026-12-11T08:00:00Z",
                              "available_at": "2026-12-11T08:05:00Z"})
        data["as_of"] = "2026-12-11T08:05:00Z"
        set_prices(data, (100, 120, 120, 90, 90))
        drawdown = build_metrics_report(validate_snapshot(data))["metrics"]["max_drawdown"]
        self.assertEqual(drawdown["value"], "-0.25")
        self.assertEqual(drawdown["start"]["session_id"], "SYNTH-3")
        self.assertEqual(drawdown["end"]["session_id"], "SYNTH-4")

    def test_flat_or_rising_prices_use_first_candle_as_both_drawdown_points(self) -> None:
        for prices in (("100",) * 4, ("100", "110", "120", "130")):
            with self.subTest(prices=prices):
                drawdown = report_with_prices(*prices)["metrics"]["max_drawdown"]
                self.assertEqual(drawdown["value"], "0")
                self.assertEqual(drawdown["start"], drawdown["end"])
                self.assertEqual(drawdown["start"]["session_id"], "SYNTH-1")

    def test_scaled_prices_keep_ratios_and_report_observation_gaps(self) -> None:
        report = report_with_prices("100000", "120000", "90000", "110000")
        self.assertEqual(report["metrics"]["period_price_change"]["value"], "0.1")
        self.assertEqual(report["metrics"]["max_drawdown"]["value"], "-0.25")
        self.assertEqual(report["coverage"], {
            "sample_count": 4, "gap_count": 3,
            "first_close_time": "2026-12-07T08:00:00Z", "last_close_time": "2026-12-10T08:00:00Z",
            "max_available_at": "2026-12-10T08:05:00Z",
        })

    def test_bounds_do_not_depend_on_callers_decimal_context(self) -> None:
        with localcontext(Context(prec=2, rounding=ROUND_UP)):
            report = report_with_prices("0.000001", "1000000000", "0.000001", "1000000000")
        self.assertEqual(report["metrics"]["period_price_change"]["value"], "999999999999999")
        self.assertEqual(report["metrics"]["max_drawdown"]["value"], "-1")

    def test_rank_drawdowns_before_display_rounding(self) -> None:
        report = report_with_prices("1000000000", "1.000002", "1.000001", "1.000003")
        drawdown = report["metrics"]["max_drawdown"]
        self.assertEqual(drawdown["value"], "-0.999999999")
        self.assertEqual(drawdown["end"]["session_id"], "SYNTH-3")

    def test_repeated_session_labels_keep_distinct_timestamps(self) -> None:
        data = decimal_snapshot_data()
        for row in data["candles"]:
            row["session_id"] = "SAME"
        drawdown = build_metrics_report(validate_snapshot(data))["metrics"]["max_drawdown"]
        self.assertEqual(drawdown["start"]["close_time"], "2026-12-08T08:00:00Z")
        self.assertEqual(drawdown["end"]["close_time"], "2026-12-09T08:00:00Z")
