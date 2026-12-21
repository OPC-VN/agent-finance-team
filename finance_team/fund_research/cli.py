"""Command-line interface for synthetic offline research."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from finance_team.fund_research.domain import ValidationError, load_snapshot
from finance_team.fund_research.forecast import ForecastRequest, forecast
from finance_team.fund_research.research import analyze
from finance_team.fund_research.report import PublishError, WorkspaceError, build_report, write_run


class SafeParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise ValidationError("arguments", "Invalid command arguments") from None


def _horizon(value: str) -> int:
    if not re.fullmatch(r"[0-9]{1,3}", value, re.ASCII):
        raise argparse.ArgumentTypeError("Invalid horizon")
    number = int(value)
    if not 1 <= number <= 512:
        raise argparse.ArgumentTypeError("Invalid horizon")
    return number


def main(argv: list[str] | None = None) -> int:
    if sys.platform != "win32":
        print("Invalid input: platform", file=sys.stderr)
        return 2
    parser = SafeParser(prog="finance_team.fund_research", add_help=False, allow_abbrev=False)
    parser.add_argument("--input", required=True)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--horizon", type=_horizon, default=1)
    try:
        args = parser.parse_args(argv)
        snapshot, input_hash = load_snapshot(Path(args.input))
        as_of = snapshot.as_of.isoformat().replace("+00:00", "Z")
        result = forecast(ForecastRequest(snapshot.asset_id, as_of, args.horizon))
        report = build_report(snapshot, analyze(snapshot), result)
        write_run(Path(args.workspace), args.run_name, report, input_hash)
        return 0
    except ValidationError as error:
        allowed = {"arguments", "json", "stale", "temporal", "text", "number", "number_range", "integer", "timestamp", "schema", "source", "candles", "overlap", "ohlcv", "duplicate", "depth", "path", "size", "horizon", "request"}
        code = error.code if error.code in allowed else "invalid"
        print(f"Invalid input: {code}", file=sys.stderr)
        return 2
    except WorkspaceError:
        print("Invalid input: workspace", file=sys.stderr)
        return 2
    except PublishError:
        print("Unable to publish output: write", file=sys.stderr)
        return 3
