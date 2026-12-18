"""Library example with generic, fictional quotes.

Run from the repository root after installing (``pip install -e .``)::

    python examples/example.py
"""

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
