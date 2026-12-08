"""Command-line entry points."""

from __future__ import annotations

import argparse

from .analysis import analyze_meals
from .demo import run_demo
from .ingest import load_cgm_csv, load_events_csv
from .report import write_report


def main() -> None:
    parser = argparse.ArgumentParser(prog="metaboloop", description="Local-first personal CGM event analysis")
    subcommands = parser.add_subparsers(dest="command", required=True)
    demo = subcommands.add_parser("demo", help="Create an offline report from synthetic data")
    demo.add_argument("--out-dir", default="metaboloop-demo")
    analyze = subcommands.add_parser("analyze", help="Summarize CGM response around logged meals")
    analyze.add_argument("--cgm", required=True, help="CGM CSV with timestamp and glucose columns")
    analyze.add_argument("--events", required=True, help="Events CSV with timestamp, type, and label columns")
    analyze.add_argument("--out-dir", default="metaboloop-report")
    analyze.add_argument("--timezone", help="IANA time zone for timestamps without UTC offsets, e.g. Asia/Shanghai")
    analyze.add_argument("--time-col", default="timestamp")
    analyze.add_argument("--glucose-col", default="glucose")
    analyze.add_argument("--glucose-unit", choices=["mg/dL", "mmol/L"], default="mg/dL")
    analyze.add_argument("--event-time-col", default="timestamp")
    analyze.add_argument("--event-type-col", default="type")
    analyze.add_argument("--event-label-col", default="label")
    args = parser.parse_args()
    if args.command == "demo":
        print(run_demo(args.out_dir))
        return
    cgm_data = load_cgm_csv(args.cgm, time_col=args.time_col, glucose_col=args.glucose_col,
                            unit=args.glucose_unit, timezone=args.timezone)
    event_data = load_events_csv(args.events, time_col=args.event_time_col,
                                 type_col=args.event_type_col, label_col=args.event_label_col,
                                 timezone=args.timezone)
    metrics, summary = analyze_meals(cgm_data.frame, event_data.frame)
    notices = cgm_data.notices + event_data.notices
    output = write_report(cgm_data.frame, event_data.frame, metrics, summary, notices, args.out_dir)
    print(f"Report: {output.resolve()}")
    print(f"Meals analyzed: {summary['analyzable_meals']} / {summary['meal_events']}")
