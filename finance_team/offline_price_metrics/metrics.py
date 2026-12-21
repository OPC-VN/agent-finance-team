"""Deterministic research metrics based on observed closing prices."""

from datetime import datetime
from decimal import Context, Decimal, ROUND_HALF_EVEN, localcontext

from finance_team.fund_research.domain import Candle, Snapshot


def _utc(value: datetime) -> str:
    return value.isoformat().replace("+00:00", "Z")


def _decimal_text(value: Decimal) -> str:
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _point(candle: Candle) -> dict[str, str]:
    return {
        "session_id": candle.session_id,
        "close_time": _utc(candle.close_time),
        "available_at": _utc(candle.available_at),
        "close_price": _decimal_text(candle.close),
    }


def _metric(value: Decimal, formula_id: str, start: Candle, end: Candle) -> dict:
    rounded = value.quantize(Decimal("0.000000000001"))
    return {
        "value": "0" if rounded.is_zero() else _decimal_text(rounded),
        "unit": "fraction",
        "formula_id": formula_id,
        "start": _point(start),
        "end": _point(end),
    }


def build_metrics_report(snapshot: Snapshot) -> dict:
    """Build a report from a snapshot accepted by the v1 validator."""
    candles = snapshot.candles
    first, last = candles[0], candles[-1]
    running_peak = drawdown_peak = trough = first
    drawdown = Decimal(0)
    with localcontext(Context(prec=40, rounding=ROUND_HALF_EVEN)):
        for candle in candles[1:]:
            if candle.close >= running_peak.close:
                # Prefer the latest equal peak for any later trough.
                running_peak = candle
                continue
            decline = candle.close / running_peak.close - 1
            if decline < drawdown:
                drawdown, drawdown_peak, trough = decline, running_peak, candle

        price_change = last.close / first.close - 1
        metrics = {
            "period_price_change": _metric(price_change, "last_close_over_first_minus_one", first, last),
            "max_drawdown": _metric(drawdown, "min_close_over_running_peak_minus_one", drawdown_peak, trough),
        }

    return {
        "schema": "investing.price_metrics.report",
        "schema_version": 1,
        "asset_id": snapshot.asset_id,
        "venue": snapshot.venue,
        "currency": snapshot.currency,
        "price_unit": snapshot.price_unit,
        "as_of": _utc(snapshot.as_of),
        "source": {"id": snapshot.source.id, "kind": snapshot.source.kind},
        "price_basis": "as_provided",
        "review_status": "needs_review",
        "coverage": {
            "sample_count": len(candles),
            "first_close_time": _utc(first.close_time),
            "last_close_time": _utc(last.close_time),
            "max_available_at": _utc(max(candle.available_at for candle in candles)),
            "gap_count": sum(following.open_time > previous.close_time for previous, following in zip(candles, candles[1:])),
        },
        "metrics": metrics,
        "limitations": ["SYNTHETIC_ONLY", "CLOSE_PRICE_AS_PROVIDED", "EXCHANGE_CALENDAR_NOT_VALIDATED"],
    }
