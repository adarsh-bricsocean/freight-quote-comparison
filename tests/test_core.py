from datetime import date
from decimal import Decimal

import pytest

from freight_quote_comparison import (
    Quote,
    compare_quotes,
    format_ranked_table,
    quotes_from_data,
)

REF = date(2026, 1, 15)


def make_quote(**overrides):
    data = dict(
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
    )
    data.update(overrides)
    return Quote(**data)


def test_total_cost_sums_every_line():
    assert make_quote().total_cost == Decimal("1625.00")


def test_surcharges_total_and_separate_lines_kept():
    quote = make_quote()
    assert quote.surcharges_total == Decimal("200.00")
    assert quote.surcharges == {"EFS": Decimal("150.00"), "EPR": Decimal("50.00")}


def test_total_with_no_surcharges_or_local_charges():
    quote = Quote(line="Solo", ocean_freight=500, validity_date="2026-02-01")
    assert quote.total_cost == Decimal("500.00")
    assert quote.currency == "USD"
    assert quote.cargo_accepted is True


def test_money_accepts_strings_and_rounds_to_cents():
    quote = make_quote(ocean_freight="100.005", surcharges={}, local_charges=0,
                       seal_charge=0)
    # Decimal quantize uses bankers rounding: 100.005 -> 100.00.
    assert quote.total_cost == Decimal("100.00")


def test_expired_before_reference_date():
    assert make_quote(validity_date="2026-01-14").is_expired(REF) is True


def test_valid_on_validity_date_itself():
    quote = make_quote(validity_date="2026-01-15")
    assert quote.is_expired(REF) is False
    assert quote.is_usable(REF) is True


def test_not_accepted_is_not_usable_even_if_valid():
    quote = make_quote(cargo_accepted=False)
    assert quote.is_expired(REF) is False
    assert quote.is_usable(REF) is False


def test_cheapest_usable_ranked_first():
    cheap_expired = make_quote(line="Charlie Ocean", ocean_freight=900,
                               surcharges={"EFS": 100}, local_charges=150,
                               seal_charge=15, validity_date="2026-01-10")
    bravo = make_quote(line="Bravo Lines", ocean_freight=1100,
                       surcharges={"EBS": 200, "CAF": 80}, local_charges=180,
                       seal_charge=20, validity_date="2026-01-20")
    result = compare_quotes([make_quote(), cheap_expired, bravo], REF)
    assert [r.quote.line for r in result.ranked] == [
        "Bravo Lines", "Alpha Shipping", "Charlie Ocean",
    ]
    assert result.cheapest_usable.quote.line == "Bravo Lines"
    assert result.cheapest_usable.total_cost == Decimal("1580.00")
    assert result.ranked[-1].status == "expired"
    assert result.warnings == ()


def test_unusable_sorted_after_usable_by_total():
    not_accepted = make_quote(line="Delta Lines", ocean_freight=1000,
                              surcharges={"EPR": 40}, local_charges=170,
                              seal_charge=20, cargo_accepted=False)
    expired = make_quote(line="Charlie Ocean", ocean_freight=900,
                         surcharges={"EFS": 100}, local_charges=150,
                         seal_charge=15, validity_date="2026-01-10")
    result = compare_quotes([not_accepted, expired, make_quote()], REF)
    assert [r.quote.line for r in result.ranked] == [
        "Alpha Shipping", "Charlie Ocean", "Delta Lines",
    ]
    assert result.ranked[2].status == "cargo not accepted"


def test_expired_and_not_accepted_status_lists_both():
    quote = make_quote(validity_date="2026-01-01", cargo_accepted=False)
    result = compare_quotes([quote], REF)
    assert result.ranked[0].status == "expired, cargo not accepted"
    assert result.cheapest_usable is None


def test_tie_breaks_on_transit_then_name():
    slow = make_quote(line="Slow Line", transit_time_days=40)
    fast = make_quote(line="Fast Line", transit_time_days=20)
    also_fast = make_quote(line="Another Fast", transit_time_days=20)
    result = compare_quotes([slow, fast, also_fast], REF)
    assert [r.quote.line for r in result.ranked] == [
        "Another Fast", "Fast Line", "Slow Line",
    ]


def test_mixed_currencies_warn():
    result = compare_quotes(
        [make_quote(), make_quote(line="Euro Line", currency="eur")], REF
    )
    assert len(result.warnings) == 1
    assert "EUR" in result.warnings[0] and "USD" in result.warnings[0]
    assert "WARNING: mixed currencies" in format_ranked_table(result)


def test_currency_normalised_to_uppercase():
    assert make_quote(currency=" usd ").currency == "USD"


@pytest.mark.parametrize(
    "overrides",
    [
        {"ocean_freight": -1},
        {"local_charges": -5},
        {"seal_charge": -1},
        {"surcharges": {"EFS": -10}},
        {"free_days_demurrage": -1},
        {"free_days_detention": -1},
        {"transit_time_days": -3},
        {"line": "  "},
        {"currency": ""},
        {"validity_date": "31-01-2026"},
        {"ocean_freight": "not-a-number"},
    ],
)
def test_invalid_quote_values_rejected(overrides):
    with pytest.raises(ValueError):
        make_quote(**overrides)


def test_from_dict_round_trip_and_unknown_field_rejected():
    # to_dict adds total_cost, which from_dict must reject as unknown.
    with pytest.raises(ValueError, match="unknown"):
        Quote.from_dict(make_quote().to_dict())
    data = make_quote().to_dict()
    del data["total_cost"]
    assert Quote.from_dict(data).total_cost == Decimal("1625.00")


def test_from_dict_missing_required_field():
    with pytest.raises(ValueError, match="missing"):
        Quote.from_dict({"line": "Alpha Shipping"})


def test_quotes_from_data_accepts_list_and_wrapped():
    item = {
        "line": "Alpha Shipping",
        "ocean_freight": 1200,
        "validity_date": "2026-01-31",
    }
    assert len(quotes_from_data([item])) == 1
    assert len(quotes_from_data({"quotes": [item]})) == 1
    with pytest.raises(ValueError):
        quotes_from_data({"nope": []})
    with pytest.raises(ValueError, match="quote #1"):
        quotes_from_data([{"line": "X"}])


def test_table_shows_rank_total_free_days_and_breakdown():
    result = compare_quotes([make_quote()], REF)
    table = format_ranked_table(result)
    assert "Quote comparison as of 2026-01-15" in table
    assert "Alpha Shipping" in table
    assert "1625.00" in table
    assert "14/14" in table
    assert "EFS 150.00" in table and "seal 25.00" in table
    assert "usable" in table


def test_empty_comparison():
    result = compare_quotes([], REF)
    assert result.ranked == ()
    assert result.cheapest_usable is None
    assert "(no quotes)" in format_ranked_table(result)
