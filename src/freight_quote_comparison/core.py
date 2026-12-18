"""Core quote model, ranking and table formatting.

A quote is one shipping line's offer for one container. Ocean freight,
each surcharge (EFS, EBS, EPR, CAF, ...), local charges and the seal
charge are kept as separate lines so the breakdown stays visible; the
total cost per container is their sum.

Ranking rule: usable quotes first -- valid (not expired on the
reference date) *and* cargo accepted -- cheapest total first. Unusable
quotes follow, also cheapest first, with the reason they are unusable.
Ties break on shorter transit time, then line name, so output is
deterministic.

All quotes in one comparison are assumed to share a currency. If they
do not, totals are still computed per quote but a warning is returned:
comparing totals across currencies without conversion is meaningless.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence, Union

Money = Union[int, float, str, Decimal]

_CENT = Decimal("0.01")


def _money(value: Money, field_name: str) -> Decimal:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{field_name} is not a valid amount: {value!r}") from exc
    if amount < 0:
        raise ValueError(f"{field_name} must not be negative: {value!r}")
    return amount.quantize(_CENT)


def _non_negative_int(value: int, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer: {value!r}")
    if value < 0:
        raise ValueError(f"{field_name} must not be negative: {value!r}")
    return value


def _parse_date(value: Union[date, str], field_name: str = "validity_date") -> date:
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value).strip())
    except ValueError as exc:
        raise ValueError(
            f"{field_name} must be an ISO date (YYYY-MM-DD): {value!r}"
        ) from exc


@dataclass(frozen=True)
class Quote:
    """One shipping line's quote for one container.

    ``surcharges`` maps a surcharge code (``"EFS"``, ``"EBS"``,
    ``"EPR"``, ``"CAF"``, ...) to its amount, kept as separate lines.
    ``validity_date`` is the last day the quote is valid (inclusive).
    """

    line: str
    ocean_freight: Money
    validity_date: Union[date, str]
    surcharges: Mapping[str, Money] = field(default_factory=dict)
    local_charges: Money = Decimal("0")
    seal_charge: Money = Decimal("0")
    free_days_demurrage: int = 0
    free_days_detention: int = 0
    transit_time_days: int = 0
    cargo_accepted: bool = True
    currency: str = "USD"

    def __post_init__(self) -> None:
        line = str(self.line).strip()
        if not line:
            raise ValueError("line must not be empty")
        currency = str(self.currency).strip().upper()
        if not currency:
            raise ValueError("currency must not be empty")
        surcharges = {
            str(code).strip().upper(): _money(amount, f"surcharges[{code!r}]")
            for code, amount in dict(self.surcharges).items()
        }
        if "" in surcharges:
            raise ValueError("surcharge codes must not be empty")
        object.__setattr__(self, "line", line)
        object.__setattr__(self, "currency", currency)
        object.__setattr__(
            self, "ocean_freight", _money(self.ocean_freight, "ocean_freight")
        )
        object.__setattr__(self, "surcharges", surcharges)
        object.__setattr__(
            self, "local_charges", _money(self.local_charges, "local_charges")
        )
        object.__setattr__(
            self, "seal_charge", _money(self.seal_charge, "seal_charge")
        )
        object.__setattr__(
            self, "validity_date", _parse_date(self.validity_date)
        )
        object.__setattr__(
            self,
            "free_days_demurrage",
            _non_negative_int(self.free_days_demurrage, "free_days_demurrage"),
        )
        object.__setattr__(
            self,
            "free_days_detention",
            _non_negative_int(self.free_days_detention, "free_days_detention"),
        )
        object.__setattr__(
            self,
            "transit_time_days",
            _non_negative_int(self.transit_time_days, "transit_time_days"),
        )
        object.__setattr__(self, "cargo_accepted", bool(self.cargo_accepted))

    @property
    def surcharges_total(self) -> Decimal:
        return sum(self.surcharges.values(), Decimal("0.00"))

    @property
    def total_cost(self) -> Decimal:
        """Total cost per container: freight + surcharges + local + seal."""
        return (
            self.ocean_freight
            + self.surcharges_total
            + self.local_charges
            + self.seal_charge
        ).quantize(_CENT)

    def is_expired(self, reference_date: Union[date, str, None] = None) -> bool:
        """True if validity ended before ``reference_date`` (default: today)."""
        ref = date.today() if reference_date is None else _parse_date(
            reference_date, "reference_date"
        )
        return self.validity_date < ref

    def is_usable(self, reference_date: Union[date, str, None] = None) -> bool:
        """Usable = not expired and the line accepts the cargo."""
        return self.cargo_accepted and not self.is_expired(reference_date)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Quote":
        """Build a quote from a plain dict (e.g. decoded JSON).

        Required keys: ``line``, ``ocean_freight``, ``validity_date``.
        Unknown keys raise ``ValueError`` so typos are not silently
        dropped from a total.
        """
        allowed = {
            "line",
            "ocean_freight",
            "surcharges",
            "local_charges",
            "seal_charge",
            "free_days_demurrage",
            "free_days_detention",
            "validity_date",
            "transit_time_days",
            "cargo_accepted",
            "currency",
        }
        unknown = set(data) - allowed
        if unknown:
            raise ValueError(f"unknown quote field(s): {sorted(unknown)}")
        missing = {"line", "ocean_freight", "validity_date"} - set(data)
        if missing:
            raise ValueError(f"missing quote field(s): {sorted(missing)}")
        return cls(**dict(data))

    def to_dict(self) -> dict[str, Any]:
        return {
            "line": self.line,
            "ocean_freight": float(self.ocean_freight),
            "surcharges": {k: float(v) for k, v in self.surcharges.items()},
            "local_charges": float(self.local_charges),
            "seal_charge": float(self.seal_charge),
            "free_days_demurrage": self.free_days_demurrage,
            "free_days_detention": self.free_days_detention,
            "validity_date": self.validity_date.isoformat(),
            "transit_time_days": self.transit_time_days,
            "cargo_accepted": self.cargo_accepted,
            "currency": self.currency,
            "total_cost": float(self.total_cost),
        }


@dataclass(frozen=True)
class RankedQuote:
    quote: Quote
    rank: int
    expired: bool
    usable: bool

    @property
    def total_cost(self) -> Decimal:
        return self.quote.total_cost

    @property
    def status(self) -> str:
        if self.usable:
            return "usable"
        reasons = []
        if self.expired:
            reasons.append("expired")
        if not self.quote.cargo_accepted:
            reasons.append("cargo not accepted")
        return ", ".join(reasons)


@dataclass(frozen=True)
class ComparisonResult:
    ranked: tuple[RankedQuote, ...]
    warnings: tuple[str, ...]
    reference_date: date

    @property
    def usable(self) -> tuple[RankedQuote, ...]:
        return tuple(r for r in self.ranked if r.usable)

    @property
    def cheapest_usable(self) -> RankedQuote | None:
        usable = self.usable
        return usable[0] if usable else None


def compare_quotes(
    quotes: Iterable[Quote],
    reference_date: Union[date, str, None] = None,
) -> ComparisonResult:
    """Rank quotes: cheapest usable first, then unusable cheapest first."""
    ref = date.today() if reference_date is None else _parse_date(
        reference_date, "reference_date"
    )
    quote_list = list(quotes)
    currencies = sorted({q.currency for q in quote_list})
    warnings: list[str] = []
    if len(currencies) > 1:
        warnings.append(
            "mixed currencies ("
            + ", ".join(currencies)
            + "): totals are compared as-is without conversion; "
            "convert all quotes to one currency before relying on the ranking"
        )

    def sort_key(quote: Quote) -> tuple[bool, Decimal, int, str]:
        # usable (False < True) first, then total, transit, name.
        return (
            not quote.is_usable(ref),
            quote.total_cost,
            quote.transit_time_days,
            quote.line.lower(),
        )

    ranked = tuple(
        RankedQuote(
            quote=quote,
            rank=index + 1,
            expired=quote.is_expired(ref),
            usable=quote.is_usable(ref),
        )
        for index, quote in enumerate(sorted(quote_list, key=sort_key))
    )
    return ComparisonResult(
        ranked=ranked, warnings=tuple(warnings), reference_date=ref
    )


def quotes_from_data(data: Any) -> list[Quote]:
    """Parse decoded JSON: a list of quotes, or ``{"quotes": [...]}``."""
    if isinstance(data, Mapping):
        if "quotes" not in data:
            raise ValueError('expected a list of quotes or {"quotes": [...]}')
        data = data["quotes"]
    if not isinstance(data, Sequence) or isinstance(data, (str, bytes)):
        raise ValueError('expected a list of quotes or {"quotes": [...]}')
    quotes = []
    for index, item in enumerate(data):
        if not isinstance(item, Mapping):
            raise ValueError(f"quote #{index + 1} is not an object")
        try:
            quotes.append(Quote.from_dict(item))
        except ValueError as exc:
            raise ValueError(f"quote #{index + 1}: {exc}") from exc
    return quotes


def load_quotes(path: Union[str, Path]) -> list[Quote]:
    """Load quotes from a JSON file (list, or ``{"quotes": [...]}``)."""
    with open(path, encoding="utf-8") as handle:
        return quotes_from_data(json.load(handle))


def format_ranked_table(result: ComparisonResult) -> str:
    """Render the ranked comparison as a plain-text table with breakdowns."""
    lines: list[str] = []
    for warning in result.warnings:
        lines.append(f"WARNING: {warning}")
    if result.warnings:
        lines.append("")
    lines.append(f"Quote comparison as of {result.reference_date.isoformat()}")
    lines.append("")

    headers = (
        "Rank",
        "Line",
        "Total",
        "Cur",
        "Transit",
        "Free dmr/dtn",
        "Valid until",
        "Status",
    )
    rows = [
        (
            str(r.rank),
            r.quote.line,
            f"{r.total_cost:.2f}",
            r.quote.currency,
            f"{r.quote.transit_time_days}d",
            f"{r.quote.free_days_demurrage}/{r.quote.free_days_detention}",
            r.quote.validity_date.isoformat(),
            r.status,
        )
        for r in result.ranked
    ]
    widths = [
        max(len(headers[i]), *(len(row[i]) for row in rows)) if rows else len(headers[i])
        for i in range(len(headers))
    ]

    def render(row: Sequence[str]) -> str:
        cells = []
        for i, cell in enumerate(row):
            # Right-align rank and total; left-align the rest.
            cells.append(cell.rjust(widths[i]) if i in (0, 2) else cell.ljust(widths[i]))
        return "  ".join(cells).rstrip()

    lines.append(render(headers))
    lines.append(render(tuple("-" * w for w in widths)))
    lines.extend(render(row) for row in rows)
    if not rows:
        lines.append("(no quotes)")

    if rows:
        lines.append("")
        lines.append("Breakdown (per container):")
        for r in result.ranked:
            q = r.quote
            parts = [f"ocean freight {q.ocean_freight:.2f}"]
            parts += [f"{code} {amount:.2f}" for code, amount in q.surcharges.items()]
            parts.append(f"local {q.local_charges:.2f}")
            parts.append(f"seal {q.seal_charge:.2f}")
            lines.append(
                f"  {r.rank}. {q.line}: "
                + " + ".join(parts)
                + f" = {r.total_cost:.2f} {q.currency}"
            )
    return "\n".join(lines)
