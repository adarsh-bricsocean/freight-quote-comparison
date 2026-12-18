"""Command-line interface: ``freight-quotes quotes.json [--as-of DATE]``."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date

from .core import compare_quotes, format_ranked_table, load_quotes


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="freight-quotes",
        description=(
            "Compare shipping line quotes from a JSON file and print a "
            "ranked table (cheapest usable quote first)."
        ),
    )
    parser.add_argument(
        "input",
        help='JSON file: a list of quotes, or {"quotes": [...]}',
    )
    parser.add_argument(
        "--as-of",
        metavar="YYYY-MM-DD",
        default=None,
        help="reference date for expiry checks (default: today)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print the ranked result as JSON instead of a table",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        reference = date.fromisoformat(args.as_of) if args.as_of else None
    except ValueError:
        print(f"error: --as-of must be YYYY-MM-DD: {args.as_of!r}", file=sys.stderr)
        return 2
    try:
        quotes = load_quotes(args.input)
    except FileNotFoundError:
        print(f"error: file not found: {args.input}", file=sys.stderr)
        return 2
    except (OSError, ValueError) as exc:
        print(f"error: could not load quotes: {exc}", file=sys.stderr)
        return 2

    result = compare_quotes(quotes, reference_date=reference)
    if args.json:
        payload = {
            "reference_date": result.reference_date.isoformat(),
            "warnings": list(result.warnings),
            "ranked": [
                {
                    "rank": r.rank,
                    "status": r.status,
                    "expired": r.expired,
                    "usable": r.usable,
                    **r.quote.to_dict(),
                }
                for r in result.ranked
            ],
        }
        print(json.dumps(payload, indent=2))
    else:
        print(format_ranked_table(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
