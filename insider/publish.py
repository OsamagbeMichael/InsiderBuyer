"""Work out every cluster and publish them for the website.

    uv run --env-file .env python -m insider.publish

Rebuilds the `clusters` table from scratch in one transaction: visitors see the old list or the
new one, never a half-finished mix. Safe to run as often as you like.
"""
import json
import re
from datetime import date, timedelta

import pandas as pd

from insider import config, db, facts
from insider.clusters import find_clusters


FIRST_DAY = date(2023, 1, 1)   # our filings start here, so sales before it are unknown


def slug(name: str, start) -> str:
    return re.sub(r"[^a-z0-9]+", "-", f"{name}-{start}".lower()).strip("-")


def to_rows(market: str, buys: pd.DataFrame, small: float, sales: pd.DataFrame, lines: dict, grid: pd.DataFrame) -> list[dict]:
    """One row per cluster: the purchases inside it, who was selling, and what the price had done before."""
    found = find_clusters(buys, min_value=small)
    if found.empty:
        return []
    rows = []
    sold = dict(tuple(sales.groupby("issuer_cik")))
    bought = {key: days for key, days in buys.groupby(["issuer_cik", "insider_cik"])["trade_date"]}
    for c in found[~found["likely_offering"].astype(bool)].to_dict("records"):
        day = buys["trade_date"].dt.date
        inside = buys[(buys["issuer_cik"] == c["issuer_cik"]) & (buys["value"] >= small)
                      & (day >= c["window_start"]) & (day <= c["window_end"])].sort_values("trade_date")
        paid = inside["value"].sum() / inside["shares"].sum()
        kinds = {person: facts.kind_of_buyer(days[days.dt.date < c["window_start"]], first, FIRST_DAY)
                 for person, first in inside.groupby("insider_cik")["trade_date"].min().items()
                 for days in [bought[c["issuer_cik"], person]]}
        ticker = None if c["ticker"] in (None, "NONE") or pd.isna(c["ticker"]) else c["ticker"]
        rows.append({
            "sec_cik": None if market == "NG" else c["issuer_cik"],   # a Nigerian company has no SEC reports
            "slug": slug(ticker or c["issuer_cik"], c["window_start"]), "issuer_cik": c["issuer_cik"],
            "market": market, "ticker": ticker, "company": c["company"],
            "window_start": c["window_start"], "window_end": c["window_end"],
            "n_insiders": c["n_insiders"], "total_value": c["total_value"],
            "currency": c["currency"], "same_price": bool(c["same_price"]),
            "sales": sales_json(sold.get(c["issuer_cik"], sales.iloc[:0]), c, small),
            "fall": fall_json(lines, market, c, paid),
            "run_up": run_up_json(lines, grid, market, c, paid),
            "habit": None if None in kinds.values() else json.dumps({kind: list(kinds.values()).count(kind) for kind in ("habit", "first", "again")}),
            "buys": json.dumps([
                {"person": b.insider_cik, "name": b.insider_name, "title": b.title or None,
                 "role": facts.role(b.title, b.is_officer, market), "date": b.trade_date.date().isoformat(), "shares": b.shares, "price": round(b.price, 4),
                 "value": round(b.value, 2), "url": b.url} | ({"habit": True} if kinds[b.insider_cik] == "habit" else {})
                for b in inside.itertuples()
            ]),
        })
    return rows


def sales_json(sales: pd.DataFrame, cluster: dict, small: float) -> str | None:
    if cluster["window_start"] - timedelta(days=facts.AROUND) < FIRST_DAY:
        return None
    return json.dumps(facts.sales_around(sales, cluster["window_start"], cluster["window_end"], small))


def fall_json(lines: dict, market: str, cluster: dict, paid: float) -> str | None:
    found = None if market == "NG" else facts.fall(lines.get(int(cluster["issuer_cik"])), cluster["window_start"], paid)
    return json.dumps(found) if found else None


def run_up_json(lines: dict, grid: pd.DataFrame, market: str, cluster: dict, paid: float) -> str | None:
    found = None if market == "NG" else facts.run_up(grid, lines, int(cluster["issuer_cik"]), cluster["window_start"], paid)
    return json.dumps(found) if found else None


def main() -> None:
    lines = facts.price_lines()
    grid = facts.price_grid(lines)
    with db.connect() as conn:
        db.init_schema(conn)
        stored = db.trade_count(conn)   # counted first: a trade arriving meanwhile triggers the next publish
        rows: dict[str, dict] = {}
        # Canada first: those companies are also in the US data, and each cluster is listed once.
        for market in ("CA", "US", "NG"):
            seen = {(r["issuer_cik"], r["window_start"]) for r in rows.values()}
            buys = db.open_market_buys(conn, FIRST_DAY.isoformat(), market)
            sales = db.open_market_sales(conn, buys["issuer_cik"].unique().tolist())
            for row in to_rows(market, buys, config.MARKETS[market]["small"], sales, lines, grid):
                if (row["issuer_cik"], row["window_start"]) in seen:
                    continue
                if row["slug"] in rows:   # two companies sharing a ticker and a date
                    row["slug"] = slug(f"{row['slug']}-{row['issuer_cik']}", "")
                rows[row["slug"]] = row

        with conn.transaction(), conn.cursor() as cur:
            cur.execute("DELETE FROM clusters")
            cur.executemany(
                """INSERT INTO clusters (slug, market, ticker, company, window_start, window_end,
                                         n_insiders, total_value, currency, same_price, buys, issuer_cik, sales, fall, habit, run_up)
                   VALUES (%(slug)s, %(market)s, %(ticker)s, %(company)s, %(window_start)s, %(window_end)s,
                           %(n_insiders)s, %(total_value)s, %(currency)s, %(same_price)s, %(buys)s,
                           %(sec_cik)s, %(sales)s, %(fall)s, %(habit)s, %(run_up)s)""",
                list(rows.values()),
            )
            cur.execute("INSERT INTO published (trades) VALUES (%s)", (stored,))
    counts = pd.Series([r["market"] for r in rows.values()]).value_counts().to_dict()
    print(f"Published {len(rows)} clusters: {counts}")


if __name__ == "__main__":
    main()
