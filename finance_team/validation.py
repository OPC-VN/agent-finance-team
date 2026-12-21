"""Validate the bounded, synthetic finance fixture contract."""

import json
import re
from datetime import date
from typing import Any

MAX_BYTES = 1_048_576
MAX_DEPTH = 10
MAX_TEXT = 2_000
MAX_ID = 128
_DECIMAL = re.compile(r"-?[0-9]{1,18}(?:\.[0-9]{1,2})?\Z")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")
_ROOT = {"schema_version", "as_of", "assumptions", "finance"}
_FINANCE = {"actual", "budget", "actual_period", "budget_period", "actual_currency", "budget_currency", "actual_unit", "budget_unit", "evidence_id"}


class ParseError(ValueError):
    """The input bytes are not a permitted JSON document."""


class ValidationError(ValueError):
    """The parsed document does not meet the fixture contract."""


class _JsonInteger:
    """Mark a JSON integer as a type rejected by every fixture field."""


def _reject_parse(*_args: Any) -> None:
    raise ParseError("Invalid input")


def _object(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            _reject_parse()
        result[key] = value
    return result


def parse_fixture(raw: bytes) -> dict:
    """Parse bounded UTF-8 JSON and validate it without modifying it."""
    if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
        _reject_parse()
    try:
        data = json.loads(
            raw.decode("utf-8"), object_pairs_hook=_object,
            parse_constant=_reject_parse, parse_int=lambda _token: _JsonInteger(),
        )
        stack = [(data, 1)]
        while stack:
            value, depth = stack.pop()
            if isinstance(value, (dict, list)):
                if depth > MAX_DEPTH:
                    _reject_parse()
                children = value.values() if isinstance(value, dict) else value
                stack.extend((child, depth + 1) for child in children if isinstance(child, (dict, list)))
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise ParseError("Invalid input") from None
    return validate_fixture(data)


def _invalid() -> None:
    raise ValidationError("Invalid fixture")


def _closed(value: object, keys: set[str]) -> dict:
    if not isinstance(value, dict) or value.keys() != keys:
        _invalid()
    return value


def _text(value: object, *, limit: int = MAX_TEXT) -> None:
    if not isinstance(value, str) or len(value) > limit or not value.strip():
        _invalid()


def _date(value: object) -> date:
    if not isinstance(value, str) or not _DATE.fullmatch(value):
        _invalid()
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValidationError("Invalid fixture") from None


def validate_fixture(data: object) -> dict:
    """Validate a closed fixture and return the unchanged object."""
    root = _closed(data, _ROOT)
    if root["schema_version"] != "finance_fixture_v1":
        _invalid()
    _date(root["as_of"])
    assumptions = root["assumptions"]
    if not isinstance(assumptions, list) or len(assumptions) > 100:
        _invalid()
    for item in assumptions:
        _text(item)
    finance = _closed(root["finance"], _FINANCE)
    for key in ("actual", "budget"):
        value = finance[key]
        if value is not None and (not isinstance(value, str) or not _DECIMAL.fullmatch(value)):
            _invalid()
    for key in ("actual_period", "budget_period", "actual_currency", "budget_currency", "actual_unit", "budget_unit"):
        _text(finance[key])
    _text(finance["evidence_id"], limit=MAX_ID)
    return root
