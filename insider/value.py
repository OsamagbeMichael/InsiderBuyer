"""Is the share price high or low for what the company earns? Compares the newest price we have with its own reports.

    uv run --env-file .env python -m insider.value

Says nothing unless the share count can be trusted: a company with two kinds of shares, or a split we can't see,
would otherwise look ten times cheaper or dearer than it is.
"""
from statistics import median

import pandas as pd

from insider import db, facts

FRESH = 60          # days the price may lag behind the newest price file
OLD_REPORT = 270    # days between the company's newest numbers and the price


def worth(figures: dict | None, report: dict | None, line: pd.DataFrame | None, newest) -> dict | None:
    """{price, on, worth, to_profit, to_sales, to_book}. Anything we can't support is left out."""
    f = figures or {}
    if line is None or line.empty or f.get("currency") != "USD" or not f.get("shares") or not f.get("shares_average") or f.get("outsiders"):
        return None
    if (report or {}).get("form") == "20-F":
        return None   # one US share of a foreign company can stand for several, or part, of its own shares
    if not 0.7 < f["shares"] / f["shares_average"] < 1.5:
        return None
    last, counted = line.iloc[-1], pd.Timestamp(f["shares_day"])
    if f["shares_day"] < f["day"]:
        return None   # the count on the front page is always newer than the numbers inside, unless it's a leftover from years ago
    if last["day"] < newest - pd.Timedelta(days=FRESH) or last["day"] > pd.Timestamp(f["day"]) + pd.Timedelta(days=OLD_REPORT):
        return None
    before = line[line["day"] <= counted]
    if before.empty:
        return None
    then, after = before.iloc[-1], line[line["day"] > counted]
    if after["doubt"].any() or abs((last["raw"] / last["price"]) / (then["raw"] / then["price"]) - 1) > 0.01:
        return None   # split since the shares were counted
    total = float(last["raw"]) * f["shares"]
    out = {"price": round(float(last["raw"]), 4), "on": last["day"].date().isoformat(), "worth": round(total)}
    for name, key in (("to_profit", "profit_12m"), ("to_sales", "sales_12m"), ("to_book", "equity")):
        if f.get(key, 0) > 0:
            out[name] = round(total / f[key], 2)
    return out


def typical(companies: list[dict]) -> dict:
    """The middle company in our list, for comparison. Fewer than 20 companies is too few to call typical."""
    out = {}
    for name in ("to_profit", "to_sales", "to_book"):
        values = [c[name] for c in companies if name in c]
        if len(values) >= 20:
            out[name] = round(median(values), 2)
    return out


def earned(f: dict) -> float | None:
    """Profit over the last 12 months for each $100 the company owns."""
    return round(100 * f["profit_12m"] / f["assets"], 1) if "profit_12m" in f and f.get("assets", 0) > 0 else None


def refresh(conn) -> int:
    """Work out every company again. Lenders are compared with lenders: a good bank earns about $1 on each $100."""
    rows, lines = db.company_figures(conn), facts.price_lines()
    newest = max((line["day"].iloc[-1] for line in lines.values()), default=None)
    found = {cik: (figures or {}, worth(figures, report, lines.get(int(cik)), newest)) for cik, figures, report in rows}
    out = {}
    for lender in (True, False):
        group = {cik: pair for cik, pair in found.items() if bool(pair[0].get("lender")) == lender}
        usual = typical([value for _, value in group.values() if value])
        returns = [r for f, _ in group.values() if (r := earned(f)) is not None]
        middle = round(median(returns), 1) if len(returns) >= 20 else None
        for cik, (f, value) in group.items():
            answer = {"earned": earned(f), "usual_earned": middle, "lender": lender}
            if value:
                answer |= value | {"usual": usual}
            out[cik] = {k: v for k, v in answer.items() if v is not None}
    return db.save_values(conn, out)


if __name__ == "__main__":
    with db.connect() as conn:
        db.init_schema(conn)
        print(f"{refresh(conn)} companies changed")
