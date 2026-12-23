"""Pull Form 4 filings from EDGAR into Postgres.

    uv run --env-file .env python -m insider.ingest --days 10

Reads the last N calendar days (weekends simply have no index). Filings already
in the database are skipped, so running it every day only fetches what is new.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from insider import db, edgar, form4


def ingest_day(conn, day: date, known: set[str]) -> tuple[int, int]:
    paths = [p for p in edgar.daily_form4_paths(day)
             if p.rsplit("/", 1)[-1].removesuffix(".txt") not in known]
    new_filings = new_trades = 0
    # Why threads: each download is ~0.3 s of waiting for SEC. 6 threads wait in parallel,
    # and edgar._get still caps the total at 8 requests a second. Saving stays on this one thread.
    with ThreadPoolExecutor(max_workers=6) as pool:
        texts = pool.map(edgar.fetch_filing, paths)
        for n, (path, text) in enumerate(zip(paths, texts), 1):
            new_filings, new_trades = _store(conn, day, path, text, known, new_filings, new_trades)
            if n % 200 == 0:
                print(f"  {day}: {n}/{len(paths)} filings read")
    return new_filings, new_trades


def _store(conn, day, path, text, known, new_filings, new_trades):
    """Parse one downloaded filing and save it. Returns the updated counts."""
    accession = path.rsplit("/", 1)[-1].removesuffix(".txt")
    if text is None:
        return new_filings, new_trades
    try:
        rows = form4.parse(text, accession, day.isoformat())
        issuer_cik = rows[0]["issuer_cik"] if rows else path.split("/")[2]
        db.save_filing(conn, accession, issuer_cik, day.isoformat(), edgar.BASE + path, rows)
    except Exception as err:  # one broken filing must not stop the day; its transaction rolled back
        print(f"  skip {accession}: {err}")
        return new_filings, new_trades
    known.add(accession)
    return new_filings + 1, new_trades + len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=3, help="how many days back to read (default 3)")
    args = parser.parse_args()

    with db.connect() as conn:
        db.init_schema(conn)
        known = db.known_accessions(conn)
        for back in range(args.days, -1, -1):  # oldest day first
            day = date.today() - timedelta(days=back)
            if day.weekday() >= 5:
                continue  # Saturday, Sunday: EDGAR publishes no daily index
            filings, trades = ingest_day(conn, day, known)
            print(f"{day}: {filings} new filings, {trades} trade lines")


if __name__ == "__main__":
    main()
