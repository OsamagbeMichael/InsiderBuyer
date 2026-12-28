import numpy as np
import pandas as pd

from insider import backtest as b


def test_a_split_needs_proof():
    assert b.split_factor(1.0, 10.0, True, None) == 10            # new share ID: a 1-for-10 reverse split
    assert b.split_factor(1200, 120, False, 10.0) == 0.1          # ten times the shares: a 10-for-1 split
    assert b.split_factor(1.0, 10.0, False, 1.0) == 1             # same shares: it really went up
    assert b.split_factor(106.0, 0.4, True, None) == 1            # a collapse must stay a collapse
    assert b.split_factor(10.0, 11.0, True, 1.0) == 1


def make(paths):
    """A grid of made-up companies, each with a daily price path."""
    days = pd.date_range("2024-01-01", periods=300)
    lines = {cik: pd.DataFrame({"day": days[:len(p)], "raw": p, "price": p}) for cik, p in paths.items()}
    shares = pd.DataFrame({"cik": list(paths), "end": pd.Timestamp("2023-09-30"), "val": 1e6})
    return b.price_table(lines), shares


def event(cik):
    return pd.DataFrame([{"cik": cik, "public": pd.Timestamp("2024-02-01"), "insiders": 3}])


def crowd():
    return {i: np.full(300, 10 + i / 1000) for i in range(1, 700)}


def test_the_edge_is_the_return_minus_similar_companies_minus_cost():
    paths = crowd() | {999: np.r_[np.full(60, 10.3), np.full(240, 12.36)]}   # up 20% after we buy
    table, shares = make(paths)
    r = b.run(event(999), table, shares, 91).iloc[0]
    assert r["used"] and abs(r["stock"] - 0.20) < 1e-4 and abs(r["edge"] - 0.19) < 1e-4


def test_a_jump_before_the_public_knew_does_not_count():
    paths = crowd() | {999: np.r_[np.full(31, 5.0), np.full(269, 10.3)]}     # doubled by the filing day
    table, shares = make(paths)
    assert abs(b.run(event(999), table, shares, 91).iloc[0]["stock"]) < 1e-6


def test_a_company_that_dies_is_sold_at_its_last_price_not_dropped():
    paths = crowd() | {999: np.r_[np.full(50, 10.3), np.full(20, 1.03)]}
    table, shares = make(paths)
    r = b.run(event(999), table, shares, 182).iloc[0]
    assert r["used"] and abs(r["stock"] + 0.9) < 1e-4


def test_certainty_is_wide_when_all_the_events_share_a_few_months():
    rng = np.random.default_rng(0)
    months = pd.to_datetime(["2024-01-05", "2024-02-05", "2024-03-05"])
    same = pd.concat([pd.DataFrame({"public": m, "edge": e + rng.normal(0, .01, 200)}) for m, e in zip(months, [-.1, 0, .1])])
    low, high = b.certainty(same)
    assert low < -0.05 and high > 0.05
