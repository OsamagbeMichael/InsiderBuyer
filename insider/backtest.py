"""Do clusters predict anything? The rules were fixed in ROADMAP.md before the first run.

    uv run --env-file .env python -m insider.backtest

For every cluster: buy once the third insider's purchase is public, hold, sell. Then compare with the
average company of the same size over exactly the same days.
"""
import json
from datetime import timedelta

import numpy as np
import pandas as pd

from insider import config, db, prices
from insider.clusters import find_clusters

HOLD_DAYS = [30, 91, 182, 365]
MAIN = 182          # the one result that counts
COST = 0.01         # buying and selling together: an estimate
CAP = 3.0           # no single stock counts for more than +300%
MIN_PRICE = 1.0
GROUPS = 10         # company sizes
MAX_SPLITS = 5
PATIENCE = 14       # days to wait for a price, since a stock doesn't appear in the files every day


# ── Prices: one clean line per company ────────────────────────────────────────────────────────────

def split_factor(before: float, after: float, new_id: bool, shares_change: float | None) -> float:
    """How many old shares one new share stands for. 1 means no split.

    The files show prices as they were, so a 1-for-10 reverse split looks like a 900% gain. A jump is treated
    as a split only with proof: the share got a new ID number, or the share count moved the opposite way.
    """
    jump = after / before
    if 0.6 < jump < 1.8:
        return 1.0
    ratio = round(jump) if jump > 1 else 1 / round(1 / jump)
    if new_id and jump >= 1.8:
        return ratio
    if shares_change and 0.7 < shares_change * jump < 1.4:
        return ratio
    return 1.0


def company_lines(closes: pd.DataFrame, symbols: pd.DataFrame, shares: pd.DataFrame) -> dict[int, pd.DataFrame]:
    """cik -> its prices by day, adjusted for splits."""
    last = symbols["quarter"].max()
    quarter = closes["day"].dt.year.astype(str) + "Q" + closes["day"].dt.quarter.astype(str)
    closes = closes.assign(quarter=quarter.where(quarter <= last, last))
    named = closes.merge(symbols, on=["quarter", "symbol"])
    # Follow the share's ID number too, so a company keeps its line in quarters when no insider filed.
    owner = named.groupby("cusip")["cik"].agg(lambda c: c.mode().iloc[0])
    closes = closes[closes["cusip"].isin(owner.index)].assign(cik=lambda d: d["cusip"].map(owner))
    main_symbol = set(zip(symbols["cik"], symbols["symbol"]))
    closes = closes[[pair in main_symbol for pair in zip(closes["cik"], closes["symbol"])]]
    closes = closes.sort_values(["cik", "day"]).drop_duplicates(["cik", "day"])

    counts = {cik: (g["end"].to_numpy(), g["val"].to_numpy(float)) for cik, g in shares.groupby("cik")}
    lines = {}
    for cik, g in closes.groupby("cik"):
        day, price, cusip = g["day"].to_numpy(), g["price"].to_numpy(float), g["cusip"].to_numpy()
        factor, doubt = np.ones(len(g)), np.zeros(len(g), dtype=bool)
        with np.errstate(divide="ignore"):
            jumps = np.flatnonzero((price[1:] / price[:-1] >= 1.8) | (price[1:] / price[:-1] <= 0.6)) + 1
        for i in jumps:
            change = None
            if cik in counts:
                ends, vals = counts[cik]
                k = np.searchsorted(ends, day[i])
                later = vals[k:k + 2]
                if k and len(later):
                    change = later[-1] / vals[k - 1]
            factor[i] = split_factor(price[i - 1], price[i], cusip[i] != cusip[i - 1], change)
            # A crash or a split? Only a steady share count proves a crash. The backtest ignores this mark; the website uses it.
            doubt[i] = factor[i] == 1 and price[i] < price[i - 1] and not (change and 0.7 < change < 1.4)
        if (factor != 1).sum() > MAX_SPLITS:
            continue   # two different shares under one symbol, not a company that splits all the time
        adjusted = price / np.cumprod(factor)
        lines[cik] = pd.DataFrame({"day": day, "raw": price, "price": adjusted, "doubt": doubt})
    return lines


# ── What to buy and when ──────────────────────────────────────────────────────────────────────────

def signals(buys: pd.DataFrame) -> pd.DataFrame:
    """One row per cluster: the company and the day its third insider's purchase became public."""
    buys = buys[buys["value"] >= config.MIN_VALUE_PER_BUY]
    found = find_clusters(buys)
    found = found[~found["likely_offering"].astype(bool)]
    by_company = dict(tuple(buys.groupby("issuer_cik")))
    rows = []
    for c in found.itertuples():
        b = by_company[c.issuer_cik]
        day = b["trade_date"].dt.date
        inside = b[(day >= c.window_start) & (day <= c.window_end)]
        filed = pd.to_datetime(inside.groupby("insider_cik")["filed_on"].min()).sort_values()
        rows.append({"cik": int(c.issuer_cik), "public": filed.iloc[config.MIN_INSIDERS - 1], "insiders": c.n_insiders})
    return pd.DataFrame(rows)


def lone_buys(buys: pd.DataFrame, clusters: pd.DataFrame) -> pd.DataFrame:
    """Purchases where nobody else at the company bought within 30 days. One per company per quarter."""
    buys = buys[buys["value"] >= config.MIN_VALUE_PER_BUY].sort_values("trade_date")
    rows = []
    for cik, b in buys.groupby("issuer_cik"):
        days, people = b["trade_date"].to_numpy(), b["insider_cik"].to_numpy()
        for i, (d, who, filed) in enumerate(zip(days, people, b["filed_on"])):
            near = np.abs(days - d) <= np.timedelta64(30, "D")
            if len(set(people[near])) == 1:
                rows.append({"cik": int(cik), "public": pd.Timestamp(filed), "insiders": 1})
    df = pd.DataFrame(rows).sort_values("public")
    return df[~df.assign(q=df["public"].dt.to_period("Q")).duplicated(["cik", "q"])].reset_index(drop=True)


# ── The test ──────────────────────────────────────────────────────────────────────────────────────

def price_table(lines: dict[int, pd.DataFrame]) -> tuple[np.ndarray, pd.DatetimeIndex, dict[int, int], np.ndarray, np.ndarray]:
    """Everything in one grid (companies down, days across), so 6,000 companies can be compared at once.

    buy[c, d]   first price on or after day d, if one appears within PATIENCE days
    sell[c, d]  the same, but a company whose prices have ended for good is sold at its last known price
    """
    days = pd.date_range(min(l["day"].iloc[0] for l in lines.values()), max(l["day"].iloc[-1] for l in lines.values()))
    row = {cik: i for i, cik in enumerate(lines)}
    shape = (len(lines), len(days))
    buy, sell, raw = (np.full(shape, np.nan, dtype="float32") for _ in range(3))
    for cik, l in lines.items():
        at = (l["day"].to_numpy() - days[0].to_numpy()).astype("timedelta64[D]").astype(int)
        full = pd.DataFrame({"p": l["price"].to_numpy(), "r": l["raw"].to_numpy()}, index=at).reindex(range(len(days)))
        ahead = full.bfill(limit=PATIENCE)
        buy[row[cik]], raw[row[cik]] = ahead["p"], ahead["r"]
        sell[row[cik]] = ahead["p"]
        if at[-1] < len(days) - 45:   # gone, not just quiet: no price in the last 45 days of data
            sell[row[cik], at[-1] + 1:] = l["price"].iloc[-1]
    return buy, days, row, sell, raw


def run(events: pd.DataFrame, table, shares: pd.DataFrame, hold: int, cap: float = CAP) -> pd.DataFrame:
    """The return of every event after `hold` days, beside the average company of the same size."""
    buy, days, row, sell, raw = table
    counts = shares[shares["cik"].isin(row)]
    out = []
    for public, group in events.groupby("public"):
        start = np.searchsorted(days, public + pd.offsets.BDay(2))   # a file's price is the close of the day before
        end = start + hold
        if end >= len(days) - 1 or start < 0:
            continue   # not enough time has passed yet
        known = counts[counts["end"] <= public - timedelta(days=60)].drop_duplicates("cik", keep="last")
        known = known[known["end"] >= public - timedelta(days=500)]
        size = np.full(len(row), np.nan)
        size[[row[c] for c in known["cik"]]] = known["val"].to_numpy(float)
        size *= raw[:, start]
        change = np.minimum(sell[:, end] / buy[:, start] - 1, cap)
        usable = np.isfinite(size) & np.isfinite(change) & (raw[:, start] >= MIN_PRICE)
        if usable.sum() < 500:
            continue
        edges = np.quantile(size[usable], np.linspace(0, 1, GROUPS + 1)[1:-1])
        bucket = np.searchsorted(edges, size)
        for e in group.itertuples():
            i = row.get(e.cik)
            if i is None or not usable[i]:
                why = ("no price line" if i is None else "no price near the day" if not np.isfinite(raw[i, start])
                       else "under $1" if raw[i, start] < MIN_PRICE else "size unknown" if not np.isfinite(size[i])
                       else "no price at the end")
                out.append({"cik": e.cik, "public": public, "used": False, "why": why})
                continue
            peers = usable & (bucket == bucket[i])
            peers[i] = False
            out.append({"cik": e.cik, "public": public, "used": True, "why": "", "insiders": e.insiders, "bucket": int(bucket[i]),
                        "stock": change[i], "peers": change[peers].mean(), "edge": change[i] - change[peers].mean() - COST})
    return pd.DataFrame(out)


def certainty(result: pd.DataFrame, draws: int = 5000, seed: int = 1) -> tuple[float, float]:
    """Middle 95% of the average edge when whole months are redrawn at random. Clusters bunch together in
    market falls, so treating them as independent would make us far too sure."""
    months = result["public"].dt.to_period("M")
    sums = result.groupby(months)["edge"].agg(["sum", "count"]).to_numpy()
    pick = np.random.default_rng(seed).integers(0, len(sums), (draws, len(sums)))
    means = sums[pick, 0].sum(1) / sums[pick, 1].sum(1)
    return tuple(np.quantile(means, [0.025, 0.975]))


def summary(result: pd.DataFrame) -> dict:
    r = result[result["used"]]
    low, high = certainty(r)
    return {"events": len(result), "used": len(r), "stock": r["stock"].mean(), "peers": r["peers"].mean(),
            "edge": r["edge"].mean(), "low": low, "high": high, "median": r["edge"].median(), "won": (r["edge"] > 0).mean()}


def load():
    with db.connect() as conn:
        buys = db.open_market_buys(conn, "2023-01-01")
    shares = prices.shares()
    lines = company_lines(prices.closes(), prices.company_symbols(), shares)
    return buys, shares, price_table(lines)


def main() -> None:
    buys, shares, table = load()
    groups = {"clusters": signals(buys)}
    groups["lone insider"] = lone_buys(buys, groups["clusters"])
    report = {name: {hold: summary(run(events, table, shares, hold)) for hold in HOLD_DAYS} for name, events in groups.items()}
    for name, by_hold in report.items():
        print(f"\n{name}\n  days   used/all        stock   peers    edge   95% range          median   beat peers")
        for hold, s in by_hold.items():
            print(f"  {hold:>4}  {s['used']:>5}/{s['events']:<5}  {s['stock']:>8.1%} {s['peers']:>7.1%} {s['edge']:>7.1%}"
                  f"   {s['low']:>6.1%} to {s['high']:<6.1%} {s['median']:>8.1%} {s['won']:>8.0%}{'   <- main' if hold == MAIN else ''}")
    out = config.ROOT / "data" / "backtest.json"
    out.write_text(json.dumps(report, indent=1, default=float))


if __name__ == "__main__":
    main()
