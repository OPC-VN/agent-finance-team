"""Deterministic synthetic examples, not investment policy."""
from decimal import Context, Decimal, ROUND_HALF_EVEN, localcontext

from finance_team.fund_research.domain import Snapshot


def analyze(snapshot: Snapshot) -> dict:
    previous, latest = snapshot.candles[-2:]
    with localcontext(Context(prec=40, rounding=ROUND_HALF_EVEN)):
        difference = latest.close - previous.close
        breach = difference.copy_abs() > previous.close * Decimal("0.05")
        fractional_return = difference / previous.close
        rounded = fractional_return.quantize(Decimal("0.000000000001"))
        result_value = format(rounded, "f").rstrip("0").rstrip(".")
        if rounded.is_zero():
            result_value = "0"
    warnings = ["ZERO_VOLUME"] if previous.volume.is_zero() or latest.volume.is_zero() else []
    return {
        "schema_version": 1,
        "asset_id": snapshot.asset_id,
        "as_of": snapshot.as_of.isoformat().replace("+00:00", "Z"),
        "return_value": result_value,
        "return_unit": "fraction",
        "return_observations": {
            label: {
                "close_time": candle.close_time.isoformat().replace("+00:00", "Z"),
                "available_at": candle.available_at.isoformat().replace("+00:00", "Z"),
            }
            for label, candle in (("previous", previous), ("latest", latest))
        },
        "risk_status": "BREACH" if breach else "WITHIN_DEMO_THRESHOLD",
        "warnings": warnings,
        "rule_based": True,
        "is_synthetic": True,
        "mandate_status": "REVIEW_REQUIRED",
        "portfolio_compliance": "UNKNOWN",
    }
