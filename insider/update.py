"""Bring the website up to date. One command for every market.

    uv run --env-file .env python -m insider.update

Asks each source "anything new?". If not, it stops there, so it is cheap to run every hour.
If so, it stores the new filings and rebuilds the list the website reads.
Safe to run at any time and as often as you like: a second copy sees the first and leaves.
"""
import sys
from datetime import date, datetime, timedelta

import psycopg

from insider import companies, config, db, ingest, ingest_ngx, issuers, prices, publish, send, value

LOOK_AGAIN = 4  # days before the newest stored filing, to pick up anything a failed run missed


def start_date(newest: date | None, today: date) -> date:
    """Where to start checking. After a long break it reaches back as far as it needs to."""
    return min(newest or today - timedelta(days=30), today) - timedelta(days=LOOK_AGAIN)


def update_us(conn) -> int:
    known, new, today = db.known_accessions(conn), 0, date.today()
    day = start_date(db.last_filed(conn, "US"), today)
    while day <= today:
        if day.weekday() < 5:   # the SEC lists nothing on Saturday and Sunday
            new += ingest.ingest_day(conn, day, known)[0]
        day += timedelta(days=1)
    if new:
        issuers.look_up_new(conn)   # is a company we haven't seen before Canadian?
    return new


def update_ng(conn) -> int:
    return ingest_ngx.ingest(conn, start_date(db.last_filed(conn, "NG"), date.today()))


def run(conn) -> bool:
    """Returns True if every source answered. One failing source never holds back the other."""
    new, healthy = {}, True
    for name, fetch in (("US and Canada", update_us), ("Nigeria", update_ng)):
        try:
            new[name] = fetch(conn)
        except Exception as err:
            healthy = False
            print(f"  {name} failed, will try again next time: {type(err).__name__}: {err}")
    print(f"{datetime.now():%Y-%m-%d %H:%M}  new filings: {new}", flush=True)
    # Compare with the last publish, not with `new`: if a run is cut off before publishing, the next one finishes the job.
    if db.trade_count(conn) != db.published_trade_count(conn):
        try:
            prices.download()   # new SEC price files arrive twice a month
        except Exception as err:   # the list is still worth publishing with the prices we have
            healthy = False
            print(f"  prices failed, will try again next time: {type(err).__name__}")
        publish.main()
    try:
        companies.refresh(conn)   # only companies new to the list, or not checked for a week
        value.refresh(conn)       # the price against those numbers
    except Exception as err:
        healthy = False
        print(f"  company reports failed, will try again next time: {type(err).__name__}: {err}")
    if config.ONLINE_DATABASE_URL and not db.latest_list_was_sent(conn):   # so a failed send is tried again next time
        try:
            send.main()
        except Exception as err:
            healthy = False
            print(f"  sending to the website failed, will try again next time: {type(err).__name__}")
    return healthy


def main() -> None:
    try:
        conn = db.connect()
    except psycopg.OperationalError:
        sys.exit("The database isn't running. Open Docker, then try again.")
    with conn:
        if not conn.execute("SELECT pg_try_advisory_lock(4243)").fetchone()[0]:   # let go when we disconnect
            sys.exit("An update is already running.")
        db.init_schema(conn)
        if not run(conn):
            sys.exit(1)


if __name__ == "__main__":
    main()
