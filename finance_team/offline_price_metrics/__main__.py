"""Command line for the synthetic offline price metrics experiment."""

import sys
from pathlib import Path

from finance_team.fund_research.cli import SafeParser
from finance_team.fund_research.domain import ValidationError, load_snapshot
from finance_team.fund_research.report import PublishError, WorkspaceError
from finance_team.offline_price_metrics.metrics import build_metrics_report
from finance_team.offline_price_metrics.output import write_metrics_run


def main(argv: list[str] | None = None) -> int:
    parser = SafeParser(prog="finance_team.offline_price_metrics", description=__doc__, allow_abbrev=False)
    parser.add_argument("--input", type=Path, required=True, help="Path to a local synthetic snapshot JSON file")
    parser.add_argument(
        "--workspace", type=Path, required=True,
        help="Existing local output directory outside the checkout or in its Git-ignored workspaces/ directory",
    )
    parser.add_argument("--run-name", required=True, help="New directory name for the report and manifest")
    try:
        args = parser.parse_args(argv)
        if sys.platform != "win32":
            raise ValidationError("platform", "Unsupported platform")
        snapshot, input_sha256 = load_snapshot(args.input)
        report = build_metrics_report(snapshot)
        write_metrics_run(args.workspace, args.run_name, report, input_sha256)
    except ValidationError as error:
        print(f"Invalid input: {error.code}", file=sys.stderr)
        return 2
    except WorkspaceError:
        print("Invalid input: workspace", file=sys.stderr)
        return 2
    except PublishError:
        print("Unable to publish output: write", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
