import json

import pandas as pd

from insider.publish import slug, to_rows


def buy(day, person, value=50_000.0, price=10.0):
    return {"issuer_cik": "1", "ticker": "ABC", "company": "Abc Inc", "insider_cik": person, "insider_name": person,
            "title": "Director", "trade_date": pd.Timestamp(2026, 1, day), "shares": value / price, "price": price,
            "value": value, "currency": "USD", "url": "https://example.org"}


def test_slug_is_safe_in_an_address():
    assert slug("BRK.A", "2026-01-02") == "brk-a-2026-01-02"
    assert slug("NG:MTNN", "2026-01-02") == "ng-mtnn-2026-01-02"


def test_a_cluster_carries_only_the_buys_inside_it():
    buys = pd.DataFrame([buy(1, "A"), buy(2, "B", price=11), buy(3, "C"), buy(3, "D", value=500), buy(20, "A")])
    (row,) = to_rows("US", buys, small=10_000)
    assert row["n_insiders"] == 3 and [b["name"] for b in json.loads(row["buys"])] == ["A", "B", "C"]
