"""Analyze financial figures and metadata from an already validated fixture."""

from decimal import (
    Context, Decimal, DivisionByZero, InvalidOperation, Overflow,
    ROUND_HALF_EVEN, localcontext,
)


def _finance_result(finance: dict) -> dict:
    if finance["actual"] is None:
        reason = "missing_actual"
    elif finance["budget"] is None:
        reason = "missing_budget"
    elif finance["actual_period"] != finance["budget_period"]:
        reason = "period_mismatch"
    elif finance["actual_currency"] != finance["budget_currency"]:
        reason = "currency_mismatch"
    elif finance["actual_unit"] != finance["budget_unit"]:
        reason = "unit_mismatch"
    else:
        calculation_context = Context(
            prec=40, rounding=ROUND_HALF_EVEN, Emin=-999999, Emax=999999,
            capitals=1, clamp=0, flags=[],
            traps=[InvalidOperation, DivisionByZero, Overflow],
        )
        with localcontext(calculation_context):
            variance = Decimal(finance["actual"]) - Decimal(finance["budget"])
            if variance.is_zero():
                variance = Decimal(0)
            result = format(variance, ".2f")
        return {"status": "available", "variance": result, "reason": None}
    return {"status": "unknown", "variance": None, "reason": reason}


def analyze_fixture(data: dict) -> dict:
    """Return the calculated financial variance without changing input."""
    return {"status": "needs_review", "finance": _finance_result(data["finance"])}
