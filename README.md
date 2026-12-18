# freight-quote-comparison

Compare shipping line quotes on a like-for-like total-cost basis.

A low ocean freight can hide high surcharges, and the cheapest quote on
paper may already be expired or may not accept the cargo at all. This
small Python library (plus a CLI) keeps every charge as a separate line,
computes the total cost per container, flags expired and
cargo-not-accepted quotes, and ranks the cheapest **usable** quote —
valid and accepted — first.

All examples use generic, fictional line names and rates.

## Features

- Quote model per container: line name, ocean freight, surcharges as
  separate lines by code (`EFS`, `EBS`, `EPR`, `CAF`, ...), local
  charges, seal charge, free days (demurrage and detention separately),
  validity date, transit time in days, cargo-acceptance flag, currency.
- Total cost per container = ocean freight + all surcharges + local
  charges + seal charge, computed with `Decimal` money arithmetic.
- Expiry check against a reference date (a quote is still valid on its
  validity date itself).
- Ranking: usable quotes (not expired **and** cargo accepted) first,
  cheapest total first; unusable quotes after them, with the reason
  (`expired`, `cargo not accepted`, or both). Ties break on shorter
  transit time, then line name, so output is deterministic.
- Ranked plain-text table with a per-quote charge breakdown.
- Currency is stored per quote. One comparison is assumed to be in a
  single currency; if quotes mix currencies, a warning is shown because
  totals are compared as-is, without conversion.
- JSON input for the CLI (a list of quotes, or `{"quotes": [...]}`),
  with unknown fields rejected so a typo cannot silently drop a charge
  from a total.
- No runtime dependencies; Python 3.9+.

## Install

From a clone of this repository:

```bash
pip install .
```

For development (adds `pytest`):

```bash
pip install -e ".[dev]"
```

## CLI usage

```bash
freight-quotes examples/quotes.json --as-of 2026-01-15
```

`--as-of YYYY-MM-DD` sets the reference date for expiry checks
(default: today). `--json` prints the ranked result as JSON instead of
a table. The input file is a JSON list of quotes, or an object with a
`"quotes"` list — see [`examples/quotes.json`](examples/quotes.json).

Verified output for the example file above:

```text
Quote comparison as of 2026-01-15

Rank  Line              Total  Cur  Transit  Free dmr/dtn  Valid until  Status
----  --------------  -------  ---  -------  ------------  -----------  ------------------
   1  Bravo Lines     1580.00  USD  32d      10/10         2026-01-20   usable
   2  Alpha Shipping  1625.00  USD  28d      14/14         2026-01-31   usable
   3  Charlie Ocean   1165.00  USD  30d      7/7           2026-01-10   expired
   4  Delta Lines     1230.00  USD  25d      14/7          2026-02-15   cargo not accepted

Breakdown (per container):
  1. Bravo Lines: ocean freight 1100.00 + CAF 80.00 + EBS 200.00 + local 180.00 + seal 20.00 = 1580.00 USD
  2. Alpha Shipping: ocean freight 1200.00 + EFS 150.00 + EPR 50.00 + local 200.00 + seal 25.00 = 1625.00 USD
  3. Charlie Ocean: ocean freight 900.00 + EFS 100.00 + local 150.00 + seal 15.00 = 1165.00 USD
  4. Delta Lines: ocean freight 1000.00 + EPR 40.00 + local 170.00 + seal 20.00 = 1230.00 USD
```

Note that Charlie Ocean is the cheapest on paper but expired before
15 Jan 2026, and Delta Lines does not accept the cargo, so Bravo Lines
is the cheapest quote that can actually be used.

Each JSON quote looks like this (only `line`, `ocean_freight` and
`validity_date` are required; the rest default to zero / accepted /
USD):

```json
{
  "line": "Alpha Shipping",
  "ocean_freight": 1200,
  "surcharges": {"EFS": 150, "EPR": 50},
  "local_charges": 200,
  "seal_charge": 25,
  "free_days_demurrage": 14,
  "free_days_detention": 14,
  "validity_date": "2026-01-31",
  "transit_time_days": 28,
  "cargo_accepted": true,
  "currency": "USD"
}
```

## Library usage

```python
from datetime import date

from freight_quote_comparison import Quote, compare_quotes, format_ranked_table

quotes = [
    Quote(
        line="Alpha Shipping",
        ocean_freight=1200,
        surcharges={"EFS": 150, "EPR": 50},
        local_charges=200,
        seal_charge=25,
        free_days_demurrage=14,
        free_days_detention=14,
        validity_date="2026-01-31",
        transit_time_days=28,
        cargo_accepted=True,
        currency="USD",
    ),
    Quote(
        line="Bravo Lines",
        ocean_freight=1100,
        surcharges={"EBS": 200, "CAF": 80},
        local_charges=180,
        seal_charge=20,
        free_days_demurrage=10,
        free_days_detention=10,
        validity_date="2026-01-20",
        transit_time_days=32,
        cargo_accepted=True,
        currency="USD",
    ),
    Quote(
        line="Charlie Ocean",
        ocean_freight=900,
        surcharges={"EFS": 100},
        local_charges=150,
        seal_charge=15,
        free_days_demurrage=7,
        free_days_detention=7,
        validity_date="2026-01-10",
        transit_time_days=30,
        cargo_accepted=True,
        currency="USD",
    ),
]

result = compare_quotes(quotes, reference_date=date(2026, 1, 15))
print(format_ranked_table(result))

cheapest = result.cheapest_usable
if cheapest is not None:
    print(
        f"\nCheapest usable: {cheapest.quote.line} "
        f"at {cheapest.total_cost:.2f} {cheapest.quote.currency} per container"
    )
```

This is [`examples/example.py`](examples/example.py); its verified
output is:

```text
Quote comparison as of 2026-01-15

Rank  Line              Total  Cur  Transit  Free dmr/dtn  Valid until  Status
----  --------------  -------  ---  -------  ------------  -----------  -------
   1  Bravo Lines     1580.00  USD  32d      10/10         2026-01-20   usable
   2  Alpha Shipping  1625.00  USD  28d      14/14         2026-01-31   usable
   3  Charlie Ocean   1165.00  USD  30d      7/7           2026-01-10   expired

Breakdown (per container):
  1. Bravo Lines: ocean freight 1100.00 + EBS 200.00 + CAF 80.00 + local 180.00 + seal 20.00 = 1580.00 USD
  2. Alpha Shipping: ocean freight 1200.00 + EFS 150.00 + EPR 50.00 + local 200.00 + seal 25.00 = 1625.00 USD
  3. Charlie Ocean: ocean freight 900.00 + EFS 100.00 + local 150.00 + seal 15.00 = 1165.00 USD

Cheapest usable: Bravo Lines at 1580.00 USD per container
```

Useful pieces of the API:

- `Quote.total_cost`, `Quote.surcharges_total`
- `Quote.is_expired(reference_date)`, `Quote.is_usable(reference_date)`
- `compare_quotes(quotes, reference_date=None)` → `ComparisonResult`
  with `.ranked`, `.usable`, `.cheapest_usable` and `.warnings`
- `load_quotes(path)` / `quotes_from_data(data)` for JSON input
- `format_ranked_table(result)` for the text table

## Running the tests

```bash
pip install -e ".[dev]"
python -m pytest
```

## Roadmap

- Optional currency conversion with user-supplied exchange rates, so
  mixed-currency quotes can be ranked in one currency.
- Destination charges and per-container-type totals (20ft / 40ft / HC)
  in one comparison.
- CSV input alongside JSON.
- A "days of validity left" column and expiry-soon flag in the table.

## Contributing

Issues and pull requests are welcome. Please keep examples generic (no
real client names, rates or credentials), add tests for new behaviour,
and make sure `python -m pytest` passes before opening a pull request.

## Licence

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 Adarsh Tiwari.
