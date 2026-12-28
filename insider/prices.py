"""Free US closing prices that still include companies that died.

Twice a month the SEC publishes "fails-to-deliver" files. We don't need the fails, only the closing price
printed on every row. A stock appears on most days, not all, and the files never forget a company that was
delisted, so the test isn't secretly run on survivors only.

    uv run --env-file .env python -m insider.prices      downloads anything new into data/prices
"""
import io
import json
import re
import time
import zipfile
from datetime import date

import pandas as pd
import requests

from insider import config

FOLDER = config.ROOT / "data" / "prices"
PRICE_URL = "https://www.sec.gov/files/data/fails-deliver-data/{}"
OTHER_URL = "https://www.sec.gov/files/data/other/fails-deliver-data/{}"   # where May 2026 landed
SHARES_URL = "https://data.sec.gov/api/xbrl/frames/dei/EntityCommonStockSharesOutstanding/shares/CY{}I.json"


def symbol(raw) -> str:
    """BRK.B, BRK-B and BRK/B are one stock."""
    return re.sub(r"[^A-Z0-9]", "", str(raw).upper())


def quarters(first: int = 2022) -> list[str]:
    today = date.today()
    return [f"{y}Q{q}" for y in range(first, today.year + 1) for q in range(1, 5)
            if (y, q) < (today.year, (today.month - 1) // 3 + 1)]


def download() -> None:
    FOLDER.mkdir(parents=True, exist_ok=True)
    today = date.today()
    wanted = {name: PRICE_URL.format(name) for y in range(2022, today.year + 1) for m in range(1, 13) for half in "ab"
              if (y, m) <= (today.year, today.month) for name in [f"cnsfails{y}{m:02}{half}.zip"]}
    wanted |= {f"shares{q}.json": SHARES_URL.format(q) for q in quarters()}
    for name, url in wanted.items():
        if (FOLDER / name).exists():
            continue
        headers = {"User-Agent": config.SEC_USER_AGENT}
        r = requests.get(url, headers=headers, timeout=60)
        if r.status_code == 404 and name.startswith("cnsfails"):
            r = requests.get(OTHER_URL.format(name), headers=headers, timeout=60)
        if r.status_code == 404:   # not published yet
            print("not out yet:", name)
        else:
            r.raise_for_status()
            (FOLDER / name).write_bytes(r.content)
        time.sleep(1 / config.REQUESTS_PER_SECOND)


def closes(first: str = "202301") -> pd.DataFrame:
    """Every price row: day, cusip (the share's own ID number), symbol, price. The price is the close before `day`.
    `first` is the earliest file to read. The backtest starts in 2023; a fall measured in 2023 needs 2022 as well."""
    frames = []
    for path in sorted(FOLDER.glob("cnsfails*.zip")):
        if path.name < f"cnsfails{first}":
            continue
        with zipfile.ZipFile(path) as z:
            raw = z.read(z.namelist()[0])
        frames.append(pd.read_csv(io.BytesIO(raw), sep="|", encoding="latin1", dtype=str, quoting=3, on_bad_lines="skip",
                                  usecols=["SETTLEMENT DATE", "CUSIP", "SYMBOL", "PRICE"]))
    df = pd.concat(frames)
    df.columns = ["day", "cusip", "symbol", "price"]
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df["day"] = pd.to_datetime(df["day"], format="%Y%m%d", errors="coerce")
    df = df[df["price"].gt(0) & df["day"].notna()]
    return df.assign(symbol=df["symbol"].map({s: symbol(s) for s in df["symbol"].unique()}))


def shares() -> pd.DataFrame:
    """Shares outstanding per company per quarter, from the front page of its own reports."""
    df = pd.concat(pd.DataFrame(json.loads(path.read_text())["data"])[["cik", "end", "val"]]
                   for path in sorted(FOLDER.glob("shares*.json")))
    df["end"] = pd.to_datetime(df["end"])
    return df[df["val"] > 0].drop_duplicates(["cik", "end"]).sort_values("end")


def company_symbols() -> pd.DataFrame:
    """Which company used which symbol in which quarter, from the SEC's insider files. A symbol can be
    reused after a company dies, so the quarter matters."""
    frames = []
    for path in sorted((config.ROOT / "data" / "bulk").glob("*.zip")):
        with zipfile.ZipFile(path) as z:
            df = pd.read_csv(z.open("SUBMISSION.tsv"), sep="\t", dtype=str, usecols=["ISSUERCIK", "ISSUERTRADINGSYMBOL"])
        frames.append(pd.DataFrame({"quarter": path.stem.upper(), "cik": pd.to_numeric(df["ISSUERCIK"]),
                                    "symbol": df["ISSUERTRADINGSYMBOL"].map(symbol)}))
    df = pd.concat(frames)
    df = df[~df["symbol"].isin(["", "NONE", "NA", "NAN"])]
    # One owner per symbol and one symbol per company, each quarter: the most used. Typos lose the vote, and
    # a company's second share class can't get mixed into its price line.
    counts = df.value_counts().reset_index(name="n").sort_values("n")
    counts = counts.drop_duplicates(["quarter", "symbol"], keep="last").drop_duplicates(["quarter", "cik"], keep="last")
    return counts[["quarter", "symbol", "cik"]]


if __name__ == "__main__":
    download()
