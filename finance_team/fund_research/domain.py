"""Strict, offline validation for synthetic market snapshots."""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
import re
import stat
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

MAX_BYTES = 1_048_576
BAD_ATTRIBUTES = 0x1000 | 0x400 | 0x40000 | 0x400000
UTC_FORMAT = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|\+00:00)$")


class ValidationError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(message)


def _reject(code: str) -> None:
    raise ValidationError(code, "Invalid snapshot input") from None


@dataclass(frozen=True, slots=True)
class Source:
    id: str
    kind: str


@dataclass(frozen=True, slots=True)
class Candle:
    session_id: str
    open_time: datetime
    close_time: datetime
    available_at: datetime
    is_final: bool
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal


@dataclass(frozen=True, slots=True)
class Snapshot:
    schema_version: int
    asset_id: str
    venue: str
    currency: str
    price_unit: str
    interval_seconds: int
    as_of: datetime
    max_age_seconds: int
    source: Source
    candles: tuple[Candle, ...]


def _object(value: Any, keys: set[str]) -> dict:
    if type(value) is not dict or value.keys() != keys:
        _reject("schema")
    return value


def _text(value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 256 or any(0xD800 <= ord(ch) <= 0xDFFF for ch in value):
        _reject("text")
    return value


def _number(value: Any) -> Decimal:
    if type(value) is not Decimal or not value.is_finite():
        _reject("number")
    sign, digits, exponent = value.as_tuple()
    if exponent < -6:
        _reject("number_range")
    if value.is_zero():
        return Decimal(0)
    # Bound the lexical representation before any arithmetic or normalization.
    if len(digits) > 12 or exponent < -6 or exponent > 9 or value.copy_abs() > Decimal("1000000000"):
        _reject("number_range")
    return value


def _integer(value: Any, minimum: int, maximum: int) -> int:
    value = _number(value)
    if value != value.to_integral_value() or value < minimum or value > maximum:
        _reject("integer")
    return int(value)


def _timestamp(value: Any) -> datetime:
    if not isinstance(value, str) or not UTC_FORMAT.fullmatch(value):
        _reject("timestamp")
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        _reject("timestamp")


def validate_snapshot(raw: dict) -> Snapshot:
    root = _object(raw, {"schema_version", "asset_id", "venue", "currency", "price_unit", "interval_seconds", "as_of", "max_age_seconds", "source", "candles"})
    version = _integer(root["schema_version"], 1, 1)
    interval = _integer(root["interval_seconds"], 1, 1_000_000_000)
    max_age = _integer(root["max_age_seconds"], 0, 1_000_000_000)
    as_of = _timestamp(root["as_of"])
    source = _object(root["source"], {"id", "kind"})
    if source["kind"] != "synthetic":
        _reject("source")
    source_value = Source(_text(source["id"]), "synthetic")
    rows = root["candles"]
    if type(rows) is not list or not 2 <= len(rows) <= 1000:
        _reject("candles")
    candles = []
    for item in rows:
        row = _object(item, {"session_id", "open_time", "close_time", "available_at", "is_final", "open", "high", "low", "close", "volume"})
        start, end, available = (_timestamp(row[name]) for name in ("open_time", "close_time", "available_at"))
        if row["is_final"] is not True or not start < end <= available <= as_of or end - start != timedelta(seconds=interval):
            _reject("temporal")
        if candles and start < candles[-1].close_time:
            _reject("overlap")
        opening, high, low, close, volume = (_number(row[name]) for name in ("open", "high", "low", "close", "volume"))
        if not (Decimal(0) < low <= min(opening, close) <= max(opening, close) <= high) or volume < 0:
            _reject("ohlcv")
        candles.append(Candle(_text(row["session_id"]), start, end, available, True, opening, high, low, close, volume))
    if as_of - candles[-1].available_at > timedelta(seconds=max_age):
        _reject("stale")
    return Snapshot(version, _text(root["asset_id"]), _text(root["venue"]), _text(root["currency"]), _text(root["price_unit"]), interval, as_of, max_age, source_value, tuple(candles))


def _pairs(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            _reject("duplicate")
        result[key] = value
    return result


def _bad_constant(_: str) -> None:
    _reject("number")


def _check_depth(value: Any) -> None:
    stack = [(value, 1)]
    while stack:
        node, depth = stack.pop()
        if depth > 12:
            _reject("depth")
        if isinstance(node, dict):
            stack.extend((child, depth + 1) for child in node.values())
        elif isinstance(node, list):
            stack.extend((child, depth + 1) for child in node)


def _read_local_file(path: Path) -> bytes:
    raw_path = os.fspath(path)
    if raw_path.startswith(("\\\\", "//")):
        _reject("path")
    try:
        absolute = Path(os.path.abspath(raw_path))
        if os.name == "nt":
            drive, tail = os.path.splitdrive(str(absolute))
            if not re.fullmatch(r"[A-Za-z]:", drive) or ":" in tail:
                _reject("path")
            for component in absolute.parts[1:]:
                name = component.rstrip(" .").split(".", 1)[0].upper()
                if name in {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"} or re.fullmatch(r"(?:COM|LPT)[1-9¹²³]", name):
                    _reject("path")
            if ctypes.windll.kernel32.GetDriveTypeW(str(absolute.anchor)) not in (2, 3, 5, 6):
                _reject("path")
        for part in (*reversed(absolute.parents), absolute):
            info = os.lstat(part)
            if os.name == "nt" and not hasattr(info, "st_file_attributes"):
                _reject("path")
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & BAD_ATTRIBUTES:
                _reject("path")
        if not stat.S_ISREG(info.st_mode):
            _reject("path")
        with open(absolute, "rb") as stream:
            data = stream.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            _reject("size")
        return data
    except ValidationError:
        raise
    except (OSError, ValueError):
        _reject("path")


def load_snapshot(path: Path) -> tuple[Snapshot, str]:
    data = _read_local_file(path)
    digest = hashlib.sha256(data).hexdigest()
    try:
        raw = json.loads(data.decode("utf-8"), parse_int=Decimal, parse_float=Decimal,
                         parse_constant=_bad_constant, object_pairs_hook=_pairs)
        _check_depth(raw)
        return validate_snapshot(raw), digest
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError, InvalidOperation):
        _reject("json")
