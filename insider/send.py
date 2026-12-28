"""Copy the finished clusters to the online database the public website reads.

    uv run --env-file .env python -m insider.send

Only the `clusters` table leaves this computer, and only the countries in ONLINE_MARKETS. The online list is
replaced in one transaction, so visitors see the old list or the new one. Safe to run again.
"""
import sys

import psycopg
from psycopg.types.json import Jsonb

from insider import config, db

COLUMNS = ["slug", "market", "ticker", "company", "window_start", "window_end", "n_insiders", "total_value",
           "currency", "same_price", "buys"]


def send(local, online, markets: list[str]) -> int:
    names = ", ".join(COLUMNS)
    rows = local.execute(f"SELECT {names} FROM clusters WHERE market = ANY(%s)", (markets,)).fetchall()
    if not rows:   # an empty list here means something is wrong at home, so leave the live site alone
        raise ValueError(f"no clusters to send for {markets}")
    with online.transaction(), online.cursor() as cur:
        cur.execute((config.ROOT / "db" / "clusters.sql").read_text())
        cur.execute("DELETE FROM clusters")
        with cur.copy(f"COPY clusters ({names}) FROM STDIN") as copy:
            for row in rows:
                copy.write_row([*row[:-1], Jsonb(row[-1])])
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
