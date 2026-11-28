"""Command-line and web server entry point for Urban AI Quality Assistant."""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from .assistant import URBAN_STATIONS, answer_urban_query, build_stations_summary
from .server import run_server


def build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="urban-ai-quality-assistant",
        description="Urban AI Quality Assistant: EPA AQI analyzer, trend forecaster, and accessible web dashboard.",
    )
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Start the local web dashboard and REST API server (default if no subcommand is given).",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Host interface to bind (default: 127.0.0.1).")
    parser.add_argument("--port", type=int, default=8000, help="Port to listen on (default: 8000).")
    parser.add_argument(
        "--station",
        default="downtown-metro",
        choices=sorted(URBAN_STATIONS.keys()),
        help="Urban station profile for CLI queries.",
    )
    parser.add_argument(
        "--ask",
        type=str,
        default=None,
        help="Ask the Urban AI Assistant a question from the command line.",
    )
    parser.add_argument(
        "--compare",
        action="store_true",
        help="Compare all urban monitoring zones sorted from cleanest to highest AQI.",
    )
    parser.add_argument(
        "--profile",
        default="general",
        choices=["general", "sensitive", "commuter", "planner"],
        help="Audience profile for tailored recommendations.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output CLI results as formatted JSON.",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    """Run the CLI or web server and return an exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.compare:
        ranked = sorted(
            build_stations_summary(),
            key=lambda item: int(item["analysis"]["overall_aqi"]),  # type: ignore[index]
        )
        if args.json:
            print(json.dumps({"stations": ranked}, indent=2))
        else:
            print("\nCity-Wide Urban Air Quality Ranking (Cleanest to Highest AQI):")
            for idx, item in enumerate(ranked, start=1):
                analysis = item["analysis"]
                print(
                    f"  {idx}. {item['name']} — AQI {analysis['overall_aqi']} "  # type: ignore[index]
                    f"({analysis['category']}) | Trend: {item['forecast']['direction']}"  # type: ignore[index]
                )
        return 0

    if args.ask is not None:
        try:
            response = answer_urban_query(
                question=args.ask,
                station_id=args.station,
                profile=args.profile,
            )
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2

        if args.json:
            print(json.dumps(response, indent=2))
        else:
            print(f"\n[{response['station_name']}] {response['headline']}")
            print(f"AQI: {response['aqi']} ({response['category']}) | Confidence: {int(response['confidence'] * 100)}%")
            print(f"\n{response['answer']}\n")
            print("Recommendations:")
            for rec in response["recommendations"]:
                print(f"  - {rec}")
        return 0

    if args.port < 1 or args.port > 65535:
        print("Error: --port must be between 1 and 65535.", file=sys.stderr)
        return 2

    run_server(host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
