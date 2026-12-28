"""Find clusters: several different insiders at one company buying within a few days.

Two layers:
  cluster_windows  plain Python, one company at a time
  find_clusters    pandas plumbing: filter, group by company, call cluster_windows, total it up
"""
from datetime import date, timedelta

import pandas as pd

from insider import config


def cluster_windows(buys: list[tuple[date, str]], window_days: int, min_insiders: int) -> list[tuple[date, date, set[str]]]:
    """Find the clusters in ONE company's buys.

    buys          list of (trade_date, insider_id), already sorted by date (oldest first).
                  The same insider can appear more than once (they bought on two days).
    window_days   how far apart buys may be and still count as "the same time".
    min_insiders  how many DIFFERENT insiders make a cluster.

    Return a list of (start, end, insiders) tuples, oldest first:
      start     date of the first buy in the cluster
      end       date of the last buy in the cluster (the last one on or before start + window_days)
      insiders  set of the different insider ids in it

    The rule, step by step:
      1. Take the earliest buy you have not used yet as `start`.
      2. Collect every buy dated on or before start + window_days.
      3. If those buys hold at least `min_insiders` different insiders, that is a cluster:
         save it, then carry on from the first buy dated AFTER its `end`.
         (So clusters never overlap and no buy is counted twice.)
      4. If not, move `start` on to the next buy and try again.
      5. Stop when no buys are left.

    Example (window_days=7, min_insiders=3):
      Jan 1 A, Jan 5 B, Jan 6 C, Jan 20 D   ->  [(Jan 1, Jan 6, {A, B, C})]
      Jan 20 D alone is never a cluster.

    Check it:  uv run pytest tests/test_clusters.py   (6 tests, all must pass)
    """
    clusters = []
    i = 0  # the finger: which buy we are standing on
    while i < len(buys):
        start = buys[i][0]
        last_day = start + timedelta(days=window_days)
        window = [buy for buy in buys[i:] if buy[0] <= last_day]
        insiders = {insider for _, insider in window}  # a set, so buying twice counts once

        if len(insiders) >= min_insiders:
            clusters.append((start, window[-1][0], insiders))
            i += len(window)  # jump past every buy we just used
        else:
            i += 1
    return clusters


def find_clusters(
    buys: pd.DataFrame,
    window_days: int = config.WINDOW_DAYS,
    min_insiders: int = config.MIN_INSIDERS,
    min_value: float = config.MIN_VALUE_PER_BUY,
) -> pd.DataFrame:
    """Every cluster across every company, one row per cluster, biggest money first."""
    columns = ["issuer_cik", "ticker", "company", "window_start", "window_end",
               "n_insiders", "insiders", "total_value", "currency", "same_price", "likely_offering"]
    buys = buys[buys["value"] >= min_value]
    if buys.empty:
        return pd.DataFrame(columns=columns)

    found = []
    # Why groupby: the cluster rule only makes sense inside one company.
    for issuer_cik, company_buys in buys.groupby("issuer_cik"):
        company_buys = company_buys.sort_values("trade_date")
        pairs = list(zip(company_buys["trade_date"].dt.date, company_buys["insider_cik"]))

        for start, end, insiders in cluster_windows(pairs, window_days, min_insiders):
            in_window = company_buys[
                (company_buys["trade_date"].dt.date >= start)
                & (company_buys["trade_date"].dt.date <= end)
                & (company_buys["insider_cik"].isin(insiders))
            ]
            # One label per person: "Jane Doe (CEO)", using their latest title.
            people = in_window.groupby("insider_cik").agg(name=("insider_name", "last"), title=("title", "last"))
            label = ", ".join(
                f"{r.name} ({r.title})" if r.title else r.name for r in people.itertuples()
            )
            found.append(
                {
                    "issuer_cik": issuer_cik,
                    "ticker": company_buys["ticker"].dropna().iloc[-1] if company_buys["ticker"].notna().any() else None,
                    "company": company_buys["company"].iloc[-1],
                    "window_start": start,
                    "window_end": end,
                    "n_insiders": len(insiders),
                    "insiders": label,
                    "total_value": round(float(in_window["value"].sum()), 2),
                    "currency": in_window["currency"].iloc[0],
                    # Separate people buying on a moving market pay different prices. One price for all
                    # is a reason to look closer; one price on ONE day is usually a share sale by the
                    # company (IPO or private placement), not insiders each choosing to buy.
                    "same_price": in_window["price"].round(4).nunique() == 1,
                    "likely_offering": start == end and in_window["price"].round(4).nunique() == 1,
                }
            )

    if not found:
        return pd.DataFrame(columns=columns)
    return pd.DataFrame(found).sort_values("total_value", ascending=False, ignore_index=True)


def since_date(days_back: int) -> str:
    return (date.today() - timedelta(days=days_back)).isoformat()
