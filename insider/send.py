"""Copy the finished clusters to the online database the public website reads.

    uv run --env-file .env python -m insider.send

Only the `clusters` and `companies` tables leave this computer, and only the countries in ONLINE_MARKETS. They are
replaced in one transaction, so visitors see the old list or the new one. Safe to run again.
"""
import sys

import psycopg
from psycopg.types.json import Jsonb

from insider import config, db

COLUMNS = ["slug", "market", "ticker", "company", "window_start", "window_end", "n_insiders", "total_value",
           "currency", "same_price", "buys", "issuer_cik", "sales", "fall", "habit", "run_up"]
COMPANY_COLUMNS = ["issuer_cik", "figures", "report", "checked_at", "news", "owners", "value"]


def fill(cur, table: str, columns: list[str], rows: list[tuple]) -> None:
    """Empty the online table and load these rows."""
    cur.execute(f"DELETE FROM {table}")
    with cur.copy(f"COPY {table} ({', '.join(columns)}) FROM STDIN") as copy:
        for row in rows:
            copy.write_row([Jsonb(v) if isinstance(v, (dict, list)) else v for v in row])


def send(local, online, markets: list[str]) -> int:
    rows = local.execute(f"SELECT {', '.join(COLUMNS)} FROM clusters WHERE market = ANY(%s)", (markets,)).fetchall()
    if not rows:   # an empty list here means something is wrong at home, so leave the live site alone
        raise ValueError(f"no clusters to send for {markets}")
    companies = local.execute(
        f"""SELECT {', '.join(COMPANY_COLUMNS)} FROM companies
            WHERE issuer_cik IN (SELECT issuer_cik FROM clusters WHERE market = ANY(%s))""", (markets,)).fetchall()
    with online.transaction(), online.cursor() as cur:
        cur.execute((config.ROOT / "db" / "clusters.sql").read_text())
        fill(cur, "clusters", COLUMNS, rows)
        fill(cur, "companies", COMPANY_COLUMNS, companies)
    db.mark_sent(local)
    return len(rows)


def main() -> None:
    if not config.ONLINE_DATABASE_URL:
        sys.exit("ONLINE_DATABASE_URL is empty in .env, so there is nowhere to send to. See DEPLOY.md.")
    if config.ONLINE_DATABASE_URL == config.DATABASE_URL:
        sys.exit("ONLINE_DATABASE_URL is the same as DATABASE_URL. It must be the hosted one.")
    with db.connect() as local, psycopg.connect(config.ONLINE_DATABASE_URL, autocommit=True, connect_timeout=20) as online:
        db.init_schema(local)
        print(f"Sent {send(local, online, config.ONLINE_MARKETS)} clusters: {', '.join(config.ONLINE_MARKETS)}")


if __name__ == "__main__":
    main()
