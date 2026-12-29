import json

import pandas as pd

from insider.publish import slug, to_rows


NO_SALES = pd.DataFrame(columns=["issuer_cik", "insider_cik", "trade_date", "planned", "value"]).astype({"trade_date": "datetime64[ns]"})


def buy(day, person, value=50_000.0, price=10.0):
    return {"issuer_cik": "1", "ticker": "ABC", "company": "Abc Inc", "insider_cik": person, "insider_name": person,
            "title": "Director", "is_officer": False, "trade_date": pd.Timestamp(2026, 1, day), "shares": value / price, "price": price,
            "value": value, "currency": "USD", "url": "https://example.org"}


def test_slug_is_safe_in_an_address():
    assert slug("BRK.A", "2026-01-02") == "brk-a-2026-01-02"
    assert slug("NG:MTNN", "2026-01-02") == "ng-mtnn-2026-01-02"


def test_a_cluster_carries_only_the_buys_inside_it():
    buys = pd.DataFrame([buy(1, "A"), buy(2, "B", price=11), buy(3, "C"), buy(3, "D", value=500), buy(20, "A")])
    (row,) = to_rows("US", buys, 10_000, NO_SALES, {}, pd.DataFrame())
    assert row["n_insiders"] == 3 and [b["name"] for b in json.loads(row["buys"])] == ["A", "B", "C"]


def test_nobody_selling_is_different_from_not_knowing():
    buys = pd.DataFrame([buy(1, "A"), buy(2, "B", price=11), buy(3, "C")])
    (row,) = to_rows("US", buys, 10_000, NO_SALES, {}, pd.DataFrame())
    assert row["sales"] == "[]" and row["fall"] is None
    early = pd.DataFrame([b | {"trade_date": b["trade_date"].replace(year=2023)} for b in buys.to_dict("records")])
    assert to_rows("US", early, 10_000, NO_SALES, {}, pd.DataFrame())[0]["sales"] is None   # we hold no sales from 2022
