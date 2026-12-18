"""Compare shipping line quotes on a like-for-like total-cost basis."""

from .core import (
    ComparisonResult,
    Quote,
    RankedQuote,
    compare_quotes,
    format_ranked_table,
    load_quotes,
    quotes_from_data,
)

__all__ = [
    "ComparisonResult",
    "Quote",
    "RankedQuote",
    "compare_quotes",
    "format_ranked_table",
    "load_quotes",
    "quotes_from_data",
]

__version__ = "0.1.0"
