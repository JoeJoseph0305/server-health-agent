"""Command-line interface."""

from __future__ import annotations

import argparse
import sys
from typing import Optional, Sequence

from .core import collect_report, exit_code_for
from .report import format_json, format_markdown


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="server-health-agent",
        description="Zero-dependency server health checks for DevOps and AI-agent workflows.",
    )
    parser.add_argument(
        "--format", choices=("markdown", "json"), default="markdown",
        help="output format (default: markdown)",
    )
    parser.add_argument(
        "--path", default="/",
        help="filesystem path to check disk usage for (default: /)",
    )
    parser.add_argument("--disk-warn", type=float, default=80.0, help="disk warn threshold %% (default: 80)")
    parser.add_argument("--disk-critical", type=float, default=95.0, help="disk critical threshold %% (default: 95)")
    parser.add_argument("--mem-warn", type=float, default=80.0, help="memory warn threshold %% (default: 80)")
    parser.add_argument("--mem-critical", type=float, default=95.0, help="memory critical threshold %% (default: 95)")
    parser.add_argument(
        "--load-warn", type=float, default=80.0,
        help="normalized load warn threshold %% (default: 80)",
    )
    parser.add_argument(
        "--load-critical", type=float, default=100.0,
        help="normalized load critical threshold %% (default: 100)",
    )
    parser.add_argument("--output", metavar="FILE", help="write the report to FILE instead of stdout")
    return parser


def _validate_thresholds(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    for label, warn, critical in (
        ("disk", args.disk_warn, args.disk_critical),
        ("mem", args.mem_warn, args.mem_critical),
        ("load", args.load_warn, args.load_critical),
    ):
        if warn < 0 or critical <= warn:
            parser.error(f"--{label}-warn must be >= 0 and less than --{label}-critical")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    _validate_thresholds(parser, args)

    report = collect_report(
        path=args.path,
        disk_warn=args.disk_warn,
        disk_critical=args.disk_critical,
        mem_warn=args.mem_warn,
        mem_critical=args.mem_critical,
        load_warn=args.load_warn,
        load_critical=args.load_critical,
    )
    text = format_json(report) if args.format == "json" else format_markdown(report)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    else:
        print(text)
    return exit_code_for(report["overall_status"])


if __name__ == "__main__":
    sys.exit(main())
