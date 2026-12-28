import numpy as np
import pandas as pd
import pytest

from insider.facts import fall, role, sales_around


@pytest.mark.parametrize("title, officer, expected", [
    ("Chief Executive Officer", True, "ceo"), ("President & CEO", True, "ceo"), ("CEO, Director", True, "ceo"),
    ("Pres., Chief Executive Officer", True, "ceo"), ("President & Chief Exec. Off", True, "ceo"), ("Co-CEO", True, "ceo"),
    ("Pres. & Prin. Exec. Officer", True, "ceo"), ("CEO B. Riley Securities, Inc.", True, "executive"),
    ("CEO of Bank Subsidiary", True, "executive"), ("Pres Vehicle Soln & CEO NA", True, "executive"),
    ("EVP/CFO", True, "cfo"), ("Chief Financial Officer & CAO", True, "cfo"), ("EVP&CFO", True, "cfo"),
    ("CFO of IM8 (US) LLC", True, "executive"), ("EVP-Finance & Deputy CFO", True, "executive"),
    ("CEO, CFO, Secretary", True, "both"), ("See Remarks", True, "executive"), (None, True, "executive"),
    ("Executive Chairman", True, "executive"), ("Director", False, "director"),
])
def test_role_from_a_us_title(title, officer, expected):
    assert role(title, officer, "US") == expected


@pytest.mark.parametrize("title, expected", [
    ("Managing Director", "ceo"), ("GMD/CEO", "ceo"), ("Managing Director, Securities", "executive"),
    ("Independent Non-Executive Director", "director"), ("Executive Director", "executive"), ("Director", "director"),
])
def test_role_from_a_nigerian_title(title, expected):
    assert role(title, False, "NG") == expected


def sale(day, person, value, planned=False):
    return {"insider_cik": person, "insider_name": person, "title": "Director", "trade_date": pd.Timestamp(day),
            "value": value, "planned": planned, "url": "https://example.org"}


def test_sales_are_grouped_by_person_and_scheduled_ones_kept_apart():
    sales = pd.DataFrame([sale("2026-03-01", "A", 50_000), sale("2026-03-02", "A", 60_000), sale("2026-03-03", "A", 500_000, True),
                          sale("2026-03-04", "B", 20_000, None), sale("2026-03-05", "C", 900), sale("2026-06-01", "D", 90_000)])
    found = sales_around(sales, "2026-03-05", "2026-03-08", small=10_000)
    assert [(r["person"], r["planned"], r["value"]) for r in found] == [("A", True, 500_000), ("A", False, 110_000), ("B", None, 20_000)]
    assert (found[1]["from"], found[1]["to"]) == ("2026-03-01", "2026-03-02")


def line(prices, raw=None, end="2026-03-01"):
    days = pd.date_range(end=end, periods=len(prices), freq="3D")
    return pd.DataFrame({"day": days, "raw": raw if raw is not None else prices, "price": prices, "doubt": False})


def test_fall_from_the_years_high():
    falling = line(np.linspace(100, 40, 130))
    found = fall(falling, "2026-03-02", paid=38)
    assert 0.60 < found["below"] < 0.63


def test_one_mistyped_price_is_not_the_high():
    prices = np.full(130, 50.0)
    prices[100] = 900
    assert fall(line(prices), "2026-03-02", paid=50)["below"] == 0


def test_a_reverse_split_is_not_a_rise_or_a_fall():
    adjusted = np.full(130, 2.0)
    raw = np.where(np.arange(130) < 70, 2.0, 20.0)   # 1 new share for 10 old ones, part way through
    found = fall(line(adjusted, raw), "2026-03-02", paid=20)
    assert found["high"] == 20 and found["below"] == 0


def test_a_crash_that_may_be_a_split_gives_no_answer():
    crash = line(np.where(np.arange(130) < 70, 2400.0, 68.0))
    assert fall(crash, "2026-03-02", paid=68)["below"] > 0.9   # the share count proved this one real
    crash.loc[70, "doubt"] = True
    assert fall(crash, "2026-03-02", paid=68) is None


def test_says_nothing_when_the_prices_cannot_support_it():
    assert fall(None, "2026-03-02", 10) is None
    assert fall(line(np.full(50, 10.0)), "2026-03-02", 10) is None           # listed five months ago
    assert fall(line(np.full(130, 10.0)), "2026-06-01", 10) is None          # prices stopped three months before
    assert fall(line(np.full(130, 10.0)), "2026-03-02", 5) is None           # looks like a split we haven't seen
