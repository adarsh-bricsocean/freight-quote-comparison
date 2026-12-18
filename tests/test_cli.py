import json

from freight_quote_comparison.cli import main

QUOTES = {
    "quotes": [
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
            "cargo_accepted": True,
            "currency": "USD",
        },
        {
            "line": "Bravo Lines",
            "ocean_freight": 1100,
            "surcharges": {"EBS": 200, "CAF": 80},
            "local_charges": 180,
            "seal_charge": 20,
            "free_days_demurrage": 10,
            "free_days_detention": 10,
            "validity_date": "2026-01-20",
            "transit_time_days": 32,
            "cargo_accepted": True,
            "currency": "USD",
        },
    ]
}


def write_quotes(tmp_path, data=QUOTES):
    path = tmp_path / "quotes.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)


def test_cli_prints_ranked_table(tmp_path, capsys):
    assert main([write_quotes(tmp_path), "--as-of", "2026-01-15"]) == 0
    out = capsys.readouterr().out
    assert out.index("Bravo Lines") < out.index("Alpha Shipping")
    assert "1580.00" in out and "1625.00" in out


def test_cli_json_output(tmp_path, capsys):
    assert main([write_quotes(tmp_path), "--as-of", "2026-01-15", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["reference_date"] == "2026-01-15"
    assert payload["warnings"] == []
    assert payload["ranked"][0]["line"] == "Bravo Lines"
    assert payload["ranked"][0]["total_cost"] == 1580.0
    assert payload["ranked"][0]["usable"] is True


def test_cli_missing_file_returns_2(tmp_path, capsys):
    assert main([str(tmp_path / "nope.json")]) == 2
    assert "file not found" in capsys.readouterr().err


def test_cli_bad_date_returns_2(tmp_path, capsys):
    assert main([write_quotes(tmp_path), "--as-of", "15-01-2026"]) == 2
    assert "--as-of" in capsys.readouterr().err


def test_cli_invalid_json_content_returns_2(tmp_path, capsys):
    path = write_quotes(tmp_path, {"quotes": [{"line": "X"}]})
    assert main([path]) == 2
    assert "could not load quotes" in capsys.readouterr().err
