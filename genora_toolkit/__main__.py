"""Command line interface for Genora AI Toolkit."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core import InputError, estimate_cost, evaluate, parse_json, read_jsonl, render_prompts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline fixtures, response checks and AI cost estimates.")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)

    render = commands.add_parser("render", help="Render prompts to JSONL.")
    render.add_argument("--template", type=Path, required=True)
    render.add_argument("--cases", type=Path, required=True)

    check = commands.add_parser("check", help="Check saved model responses.")
    check.add_argument("--cases", type=Path, required=True)
    check.add_argument("--responses", type=Path, required=True)

    cost = commands.add_parser("cost", help="Estimate text-token costs from usage records.")
    cost.add_argument("--usage", type=Path, required=True)
    cost.add_argument("--rates", type=Path, required=True)

    args = parser.parse_args(argv)
    try:
        if args.command == "render":
            result = render_prompts(args.template.read_text(encoding="utf-8"), read_jsonl(args.cases))
            for row in result:
                print(json.dumps(row, ensure_ascii=True))
            return 0
        if args.command == "check":
            report = evaluate(read_jsonl(args.cases), read_jsonl(args.responses))
            print(json.dumps(report, indent=2, ensure_ascii=True))
            return 1 if report["failed"] else 0
        report = estimate_cost(read_jsonl(args.usage), parse_json(args.rates.read_text(encoding="utf-8")))
        print(json.dumps(report, indent=2, ensure_ascii=True))
        return 0
    except (OSError, ValueError, RecursionError) as exc:
        print(f"genora: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
