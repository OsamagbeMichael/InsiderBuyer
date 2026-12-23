"""US history: load the SEC's quarterly bulk files (every Form 4 back to 2006, already flattened).

    uv run --env-file .env python -m insider.bulk --from 2023q1 --to 2026q3

One zip per quarter holds three tables we need: SUBMISSION (the filing), REPORTINGOWNER (who)
and NONDERIV_TRANS (the trades). We join them, keep buys and sales, and COPY them into Postgres.
"""
import argparse
import io
import zipfile

import pandas as pd

from insider import config, db, edgar

# The SEC moved newer quarters to a second folder, so we try both.
FOLDERS = [
    "https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/",
    "https://www.sec.gov/files/datastandardsinnovation/data/insider-transactions-data-sets/",
]
COLUMNS = ["accession", "line_no", "market", "currency", "issuer_cik", "ticker", "company", "insider_cik",
           "insider_name", "title", "is_officer", "is_director", "planned", "trade_date", "code", "shares",
           "price", "shares_after", "filed_on"]


def quarters(first: str, last: str) -> list[str]:
    year, q = int(first[:4]), int(first[-1])
    out = []
    while f"{year}q{q}" <= last:
        out.append(f"{year}q{q}")
        year, q = (year + 1, 1) if q == 4 else (year, q + 1)
    return out


def download(quarter: str) -> bytes | None:
    cached = config.ROOT / "data" / "bulk" / f"{quarter}.zip"
    if cached.exists():
        return cached.read_bytes()
    for folder in FOLDERS:
        r = edgar._get(f"{folder}{quarter}_form345.zip")
        if r is not None:
            cached.parent.mkdir(parents=True, exist_ok=True)
            cached.write_bytes(r.content)
            return r.content
    return None


def to_trades(zipped: bytes) -> pd.DataFrame:
    """Join the three SEC tables into rows shaped like our trades table."""
    with zipfile.ZipFile(io.BytesIO(zipped)) as z:
        def table(name, cols):
            with z.open(f"{name}.tsv") as f:
                # Why dtype=str: IDs like 0001555279 would lose their zeros as numbers.
                return pd.read_csv(f, sep="\t", dtype=str, usecols=lambda c: c in cols, quoting=3)

        sub = table("SUBMISSION", {"ACCESSION_NUMBER", "FILING_DATE", "DOCUMENT_TYPE", "ISSUERCIK",
                                   "ISSUERNAME", "ISSUERTRADINGSYMBOL", "AFF10B5ONE"})
        own = table("REPORTINGOWNER", {"ACCESSION_NUMBER", "RPTOWNERCIK", "RPTOWNERNAME",
                                       "RPTOWNER_RELATIONSHIP", "RPTOWNER_TITLE"})
        tx = table("NONDERIV_TRANS", {"ACCESSION_NUMBER", "TRANS_DATE", "TRANS_CODE", "TRANS_SHARES",
                                      "TRANS_PRICEPERSHARE", "SHRS_OWND_FOLWNG_TRANS"})

    if "AFF10B5ONE" not in sub:   # the 10b5-1 box only exists from 2023
        sub["AFF10B5ONE"] = None
    tx = tx[tx["TRANS_CODE"].isin(["P", "S"])]
    sub = sub[sub["DOCUMENT_TYPE"] == "4"]
    # First owner only, same rule as form4.py: joint filers report the same shares.
    own = own.drop_duplicates("ACCESSION_NUMBER")
    df = tx.merge(sub, on="ACCESSION_NUMBER").merge(own, on="ACCESSION_NUMBER")

    role = df["RPTOWNER_RELATIONSHIP"].fillna("")
    is_director = role.str.contains("Director")
    ticker = df["ISSUERTRADINGSYMBOL"].str.strip().str.upper()
    flag = df["AFF10B5ONE"].str.strip().str.lower()
    out = pd.DataFrame({
        "accession": df["ACCESSION_NUMBER"],
        "line_no": df.groupby("ACCESSION_NUMBER").cumcount(),
        "market": "US", "currency": "USD",
        "issuer_cik": df["ISSUERCIK"].str.lstrip("0"),
        "ticker": ticker.where(~ticker.isin(["", "NONE", "N/A", "NA"])),
        "company": df["ISSUERNAME"],
        "insider_cik": df["RPTOWNERCIK"].str.lstrip("0"),
        "insider_name": df["RPTOWNERNAME"],
        "title": df["RPTOWNER_TITLE"].fillna(is_director.map({True: "Director", False: None})),
        "is_officer": role.str.contains("Officer"),
        "is_director": is_director,
        "planned": flag.map({"1": True, "true": True, "0": False, "false": False}),
        "trade_date": pd.to_datetime(df["TRANS_DATE"], format="%d-%b-%Y", errors="coerce"),
        "code": df["TRANS_CODE"],
        "shares": pd.to_numeric(df["TRANS_SHARES"], errors="coerce"),
        "price": pd.to_numeric(df["TRANS_PRICEPERSHARE"], errors="coerce"),
        "shares_after": pd.to_numeric(df["SHRS_OWND_FOLWNG_TRANS"], errors="coerce"),
        "filed_on": pd.to_datetime(df["FILING_DATE"], format="%d-%b-%Y", errors="coerce"),
    })
    out = out.dropna(subset=["trade_date", "filed_on", "shares", "company", "insider_cik", "insider_name"])
    # Filers mistype years. A trade cannot happen after it was reported.
    return out[out["trade_date"].between("2000-01-01", out["filed_on"])][COLUMNS]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from", dest="first", default="2023q1")
    parser.add_argument("--to", dest="last", default="2026q3")
    args = parser.parse_args()
    with db.connect() as conn:
        db.init_schema(conn)
        for quarter in quarters(args.first, args.last):
            zipped = download(quarter)
            if zipped is None:
                print(f"{quarter}: not published yet")
                continue
            filings, trades = db.copy_trades(conn, to_trades(zipped))
            print(f"{quarter}: {filings:,} new filings, {trades:,} buys and sales")


if __name__ == "__main__":
    main()
