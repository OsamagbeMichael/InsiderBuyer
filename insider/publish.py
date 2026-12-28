"""Work out every cluster and publish them for the website.

    uv run --env-file .env python -m insider.publish

Rebuilds the `clusters` table from scratch in one transaction: visitors see the old list or the
new one, never a half-finished mix. Safe to run as often as you like.
"""
import json
import re

import pandas as pd

from insider import config, db
from insider.clusters import find_clusters


def slug(name: str, start) -> str:
    return re.sub(r"[^a-z0-9]+", "-", f"{name}-{start}".lower()).strip("-")


def to_rows(market: str, buys: pd.DataFrame, small: float) -> list[dict]:
    """One row per cluster, with the purchases inside it."""
    found = find_clusters(buys, min_value=small)
    if found.empty:
        return []
    rows = []
    for c in found[~found["likely_offering"].astype(bool)].to_dict("records"):
        day = buys["trade_date"].dt.date
        inside = buys[(buys["issuer_cik"] == c["issuer_cik"]) & (buys["value"] >= small)
                      & (day >= c["window_start"]) & (day <= c["window_end"])].sort_values("trade_date")
        ticker = None if c["ticker"] in (None, "NONE") or pd.isna(c["ticker"]) else c["ticker"]
        rows.append({
            "slug": slug(ticker or c["issuer_cik"], c["window_start"]), "issuer_cik": c["issuer_cik"],
            "market": market, "ticker": ticker, "company": c["company"],
            "window_start": c["window_start"], "window_end": c["window_end"],
            "n_insiders": c["n_insiders"], "total_value": c["total_value"],
            "currency": c["currency"], "same_price": bool(c["same_price"]),
            "buys": json.dumps([
                {"person": b.insider_cik, "name": b.insider_name, "title": b.title or None,
                 "date": b.trade_date.date().isoformat(), "shares": b.shares, "price": round(b.price, 4),
                 "value": round(b.value, 2), "url": b.url}
                for b in inside.itertuples()
            ]),
        })
    return rows


def main() -> None:
    with db.connect() as conn:
        db.init_schema(conn)
        stored = db.trade_count(conn)   # counted first: a trade arriving meanwhile triggers the next publish
        rows: dict[str, dict] = {}
        # Canada first: those companies are also in the US data, and each cluster is listed once.
        for market in ("CA", "US", "NG"):
            seen = {(r["issuer_cik"], r["window_start"]) for r in rows.values()}
            for row in to_rows(market, db.open_market_buys(conn, "2023-01-01", market), config.MARKETS[market]["small"]):
                if (row["issuer_cik"], row["window_start"]) in seen:
                    continue
                if row["slug"] in rows:   # two companies sharing a ticker and a date
                    row["slug"] = slug(f"{row['slug']}-{row['issuer_cik']}", "")
                rows[row["slug"]] = row

        with conn.transaction(), conn.cursor() as cur:
            cur.execute("DELETE FROM clusters")
            cur.executemany(
                """INSERT INTO clusters (slug, market, ticker, company, window_start, window_end,
                                         n_insiders, total_value, currency, same_price, buys)
                   VALUES (%(slug)s, %(market)s, %(ticker)s, %(company)s, %(window_start)s, %(window_end)s,
                           %(n_insiders)s, %(total_value)s, %(currency)s, %(same_price)s, %(buys)s)""",
                list(rows.values()),
            )
            cur.execute("INSERT INTO published (trades) VALUES (%s)", (stored,))
    counts = pd.Series([r["market"] for r in rows.values()]).value_counts().to_dict()
    print(f"Published {len(rows)} clusters: {counts}")


if __name__ == "__main__":
    main()
