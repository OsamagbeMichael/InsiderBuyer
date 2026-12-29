import pandas as pd
import pytest

from insider.value import earned, typical, worth

FIGURES = {"currency": "USD", "day": "2026-09-30", "shares": 1000, "shares_day": "2026-10-20", "shares_average": 990,
           "profit_12m": 500, "sales_12m": 4000, "equity": 2000}
NEWEST = pd.Timestamp("2026-12-15")


def line(raw=(8.0, 9.0, 10.0), price=None, doubt=(False, False, False)):
    return pd.DataFrame({"day": pd.to_datetime(["2026-10-01", "2026-11-15", "2026-12-14"]), "raw": raw, "price": price or raw, "doubt": doubt})


def test_worth_is_price_times_shares():
    assert worth(FIGURES, {"form": "10-K"}, line(), NEWEST) == {
        "price": 10, "on": "2026-12-14", "worth": 10_000, "to_profit": 20, "to_sales": 2.5, "to_book": 5}


def test_a_loss_has_no_price_to_profit():
    assert "to_profit" not in worth(FIGURES | {"profit_12m": -500}, None, line(), NEWEST)


@pytest.mark.parametrize("change", [
    {"shares_average": 400},          # a second kind of share, or a typing mistake
    {"shares_average": None}, {"currency": "CAD"}, {"day": "2025-12-31"},
    {"shares_day": "2022-08-05"},     # OPAL: the only count without a share class was four years old
    {"outsiders": True},
])
def test_says_nothing_when_the_numbers_cannot_be_trusted(change):
    assert worth(FIGURES | change, None, line(), NEWEST) is None


def test_says_nothing_after_a_split_an_old_price_or_a_foreign_report():
    assert worth(FIGURES, None, line(raw=(8.0, 90.0, 100.0), price=(8.0, 9.0, 10.0)), NEWEST) is None
    assert worth(FIGURES, None, line(doubt=(False, True, False)), NEWEST) is None
    assert worth(FIGURES, None, line(), NEWEST + pd.Timedelta(days=90)) is None
    assert worth(FIGURES, {"form": "20-F"}, line(), NEWEST) is None
    assert worth(FIGURES, None, None, NEWEST) is None


def test_typical_needs_enough_companies():
    assert typical([{"to_profit": 10}] * 19) == {}
    assert typical([{"to_profit": n} for n in range(21)]) == {"to_profit": 10}


def test_earned_on_each_100_dollars():
    assert earned({"profit_12m": 6, "assets": 200}) == 3
    assert earned({"assets": 200}) is None
