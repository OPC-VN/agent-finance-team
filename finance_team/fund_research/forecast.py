"""Forecast contract: no model is configured in the offline prototype."""
from dataclasses import dataclass

from finance_team.fund_research.domain import ValidationError, _text, _timestamp


@dataclass(frozen=True, slots=True)
class ForecastRequest:
    asset_id: str
    as_of: str
    horizon: int

    def __post_init__(self) -> None:
        _text(self.asset_id)
        _timestamp(self.as_of)
        if type(self.horizon) is not int or not 1 <= self.horizon <= 512:
            raise ValidationError("horizon", "Invalid forecast request") from None


@dataclass(frozen=True, slots=True)
class ForecastResult:
    status: str
    reason: str


def forecast(request: ForecastRequest) -> ForecastResult:
    if not isinstance(request, ForecastRequest):
        raise ValidationError("request", "Invalid forecast request") from None
    return ForecastResult(status="unavailable", reason="forecast adapter not configured")
