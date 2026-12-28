"""Facts about one cluster: who bought, who was selling, and how far the price had fallen first.

Facts only. Nothing here is a score, and nothing claims to say what the share price will do.
"""
import pickle
import re

import pandas as pd

from insider import backtest, prices

AROUND = 30          # days before and after the cluster to look for sales
YEAR = 365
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
