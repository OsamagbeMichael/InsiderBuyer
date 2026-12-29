"""Facts about one cluster: who bought, who was selling, and how far the price had fallen first.

Facts only. Nothing here is a score, and nothing claims to say what the share price will do.
"""
import pickle
import re

import pandas as pd

from insider import backtest, prices

AROUND = 30          # days before and after the cluster to look for sales
YEAR = 365
HABIT_YEARS = 2      # the same month in this many earlier years makes a habit
LINES = prices.FOLDER / "lines.pkl"

# ── Who bought ────────────────────────────────────────────────────────────────────────────────────

# The job must be for the whole company. "CEO, Director" is; "CEO of Bank Subsidiary" and "CEO NA" run one part of it.
_WHOLE = r"(?=\s*(?:$|[,;/&.\-]|and\b|director\b))"
_CEO = re.compile(rf"\bCEO\b{_WHOLE}|\bchief exec(?:utive|\.)?(?: off(?:icer|\.)?)?{_WHOLE}|\bprin(?:cipal|\.) exec", re.I)
_CFO = re.compile(rf"\bCFO\b{_WHOLE}|\bchief financial off(?:icer|\.)?{_WHOLE}|\bPFO\b|\bprin(?:cipal|\.) financial", re.I)
_NOT_THE_CHIEF = re.compile(r"\b(deputy|former|assistant)\b", re.I)


def role(title: str | None, is_officer: bool, market: str) -> str:
    """ceo, cfo, both, executive or director, from the job title in the filing."""
    title = title or ""
    if not _NOT_THE_CHIEF.search(title):
        ceo, cfo = bool(_CEO.search(title)), bool(_CFO.search(title))
        # In Nigeria "Managing Director" is the chief executive. "Managing Director, Securities" runs one part.
        ceo = ceo or (market == "NG" and bool(re.fullmatch(r"(group )?managing director", title.strip(), re.I)))
        if ceo or cfo:
            return "both" if ceo and cfo else "ceo" if ceo else "cfo"
    if market == "NG":   # Nigerian notices have no officer box to tick, so the title decides
        board = re.search(r"non[\s-]*executive", title, re.I) or re.match(r"(director|chairman)\b", title, re.I)
        return "director" if board else "executive"
    return "executive" if is_officer else "director"


# ── Do they buy every year? ───────────────────────────────────────────────────────────────────────

def kind_of_buyer(earlier: pd.Series, bought, first_day) -> str | None:
    """habit, first or again, from the days this person bought here before. None when our records don't go back far enough.

    Someone who buys every December is probably following a routine. Research found those purchases say little
    about the company, unlike purchases that break the pattern.
    """
    bought = pd.Timestamp(bought)
    if bought < pd.Timestamp(first_day) + pd.DateOffset(years=HABIT_YEARS):
        return None
    months = {(d.year, d.month) for d in earlier}
    if all((bought.year - n, bought.month) in months for n in range(1, HABIT_YEARS + 1)):
        return "habit"
    return "again" if len(earlier) else "first"


# ── Is anyone selling? ────────────────────────────────────────────────────────────────────────────

def sales_around(sales: pd.DataFrame, start, end, small: float) -> list[dict]:
    """One row per person who sold within AROUND days, largest first. Scheduled sales stay separate from the rest."""
    day = sales["trade_date"]
    near = sales[(day >= pd.Timestamp(start) - pd.Timedelta(days=AROUND)) & (day <= pd.Timestamp(end) + pd.Timedelta(days=AROUND))]
    rows = []
    # dropna=False keeps the filings that didn't say whether the sale was scheduled
    for (person, planned), s in near.sort_values("trade_date").groupby(["insider_cik", "planned"], dropna=False):
        value = float(s["value"].sum())
        if value >= small:
            last = s.iloc[-1]
            rows.append({"person": person, "name": last["insider_name"], "title": last["title"] or None,
                         "planned": None if pd.isna(planned) else bool(planned), "value": round(value, 2),
                         "from": s["trade_date"].iloc[0].date().isoformat(), "to": last["trade_date"].date().isoformat(),
                         "url": last["url"]})
    return sorted(rows, key=lambda r: -r["value"])


# ── Bought after a big fall? ──────────────────────────────────────────────────────────────────────

def price_lines() -> dict[int, pd.DataFrame]:
    """Every company's prices, adjusted for splits. Slow to work out, so the answer is kept until a new file arrives."""
    files = sorted(p.name for p in prices.FOLDER.glob("*") if p.suffix in (".zip", ".json"))
    if LINES.exists():
        saved = pickle.loads(LINES.read_bytes())   # written by this function, never downloaded
        if saved["files"] == files:
            return saved["lines"]
    if not files:
        return {}
    lines = backtest.company_lines(prices.closes(first="202201"), prices.company_symbols(), prices.shares())
    LINES.write_bytes(pickle.dumps({"files": files, "lines": lines}))
    return lines


def fall(line: pd.DataFrame | None, start, paid: float) -> dict | None:
    """How far below the year's highest close the insiders paid. None when the prices can't support an answer.

    The SEC's files skip days, so the true high may be higher and the true fall bigger. That is why the site says "at least".
    """
    if line is None:
        return None
    start = pd.Timestamp(start)
    year = line[(line["day"] >= start - pd.Timedelta(days=YEAR)) & (line["day"] < start)]
    if len(year) < 40 or year["day"].iloc[0] > start - pd.Timedelta(days=300) or year["day"].iloc[-1] < start - pd.Timedelta(days=60):
        return None   # too few prices, listed too recently, or the prices stop too early
    last = year.iloc[-1]
    # A split we can't see yet, or a price typed in another currency, would look like a fall. Leave those out.
    if not 0.55 < paid / last["raw"] < 1.6:
        return None
    today = year["price"] * (last["raw"] / last["price"])   # the year's prices in the shares of the day they bought
    steady = today.rolling(3, center=True).median()          # one mistyped price can't become "the high"
    high = float(steady.max())
    if year.loc[steady.idxmax():, "doubt"].iloc[1:].any():
        return None   # a crash since the high that might only be a share split
    return {"high": round(high, 4), "on": year.loc[steady.idxmax(), "day"].date().isoformat(),
            "paid": round(paid, 4), "below": round(max(0.0, 1 - paid / high), 4)}


# ── Was the price rising? ─────────────────────────────────────────────────────────────────────────

NEAR = 21   # days a price may be away from the day we want


def price_grid(lines: dict[int, pd.DataFrame]) -> pd.DataFrame:
    """Days down, companies across, each gap filled with the last known price for up to NEAR days."""
    if not lines:
        return pd.DataFrame()
    grid = pd.DataFrame({cik: line.set_index("day")["price"] for cik, line in lines.items()}, dtype="float32")
    return grid.reindex(pd.date_range(grid.index.min(), grid.index.max())).ffill(limit=NEAR)


def run_up(grid: pd.DataFrame, lines: dict[int, pd.DataFrame], cik: int, start, paid: float) -> dict | None:
    """How much the price changed in the year before they bought, beside the middle US-listed company."""
    if grid.empty:
        return None
    # The SEC's price files arrive weeks late, so for a new cluster the year ends at the newest price we have.
    bought = pd.Timestamp(start)
    now = min(bought - pd.Timedelta(days=1), grid.index[-1])
    if now < bought - pd.Timedelta(days=60):
        return None
    then = now - pd.Timedelta(days=YEAR)
    line = lines.get(cik)
    if line is None or then not in grid.index:
        return None
    before = line[line["day"] <= now]
    # Same guards as fall(): a split we can't see must never look like a rise or a crash.
    if before.empty or before.loc[before["day"] > then - pd.Timedelta(days=NEAR), "doubt"].any() or not 0.55 < paid / before["raw"].iloc[-1] < 1.6:
        return None
    changes = grid.loc[now] / grid.loc[then] - 1
    if pd.isna(changes[cik]):
        return None
    return {"change": round(float(changes[cik]), 4), "usual": round(float(changes.median()), 4),
            "to": now.date().isoformat()}
