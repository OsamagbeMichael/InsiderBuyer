"""Everything that touches PostgreSQL. Other files never write SQL themselves."""
import hashlib

import pandas as pd
import psycopg
from psycopg.types.json import Jsonb

from insider import config


def connect() -> psycopg.Connection:
    # Why autocommit: without it, the first SELECT opens a transaction that stays open, and every
    # `with conn.transaction()` below becomes a savepoint inside it, so nothing is saved until exit.
    # With it, each `conn.transaction()` block is its own real transaction and commits on its own.
    return psycopg.connect(config.DATABASE_URL, autocommit=True)


def init_schema(conn) -> None:
    """Apply the files in db/, but only when one has changed since the last time.

    Why: ALTER TABLE locks whole tables. Two ingests starting together once deadlocked here.
    The advisory lock lets one in at a time, and the stored hash lets the rest skip the work.
    """
    sql = (config.ROOT / "db" / "schema.sql").read_text() + (config.ROOT / "db" / "clusters.sql").read_text()
    version = hashlib.sha256(sql.encode()).hexdigest()
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(4242)")   # any fixed number; released at the end
        conn.execute("CREATE TABLE IF NOT EXISTS schema_version (hash text PRIMARY KEY)")
        if conn.execute("SELECT 1 FROM schema_version WHERE hash = %s", (version,)).fetchone():
            return
        conn.execute(sql)
        conn.execute("DELETE FROM schema_version")
        conn.execute("INSERT INTO schema_version VALUES (%s)", (version,))


def known_accessions(conn) -> set[str]:
    return {row[0] for row in conn.execute("SELECT accession FROM filings")}


def save_filing(conn, accession: str, issuer_cik: str, filed_on: str, url: str, trades: list[dict],
                market: str = "US", status: str = "ok", note: str | None = None) -> None:
    """Store one filing and its trades together, so a crash never leaves half a filing."""
    with conn.transaction():
        conn.execute(
            "INSERT INTO filings (accession, issuer_cik, filed_on, url, market, status, note) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s) "
            "ON CONFLICT (accession) DO NOTHING",
            (accession, issuer_cik, filed_on, url, market, status, note),
        )
        with conn.cursor() as cur:
            # Why named placeholders: each dict from form4.parse fills the row by key.
            cur.executemany(
                """INSERT INTO trades (accession, line_no, issuer_cik, ticker, company, insider_cik,
                       insider_name, title, is_officer, is_director, trade_date, code, shares,
                       price, shares_after, filed_on, market, currency, planned)
                   VALUES (%(accession)s, %(line_no)s, %(issuer_cik)s, %(ticker)s, %(company)s,
                       %(insider_cik)s, %(insider_name)s, %(title)s, %(is_officer)s, %(is_director)s,
                       %(trade_date)s, %(code)s, %(shares)s, %(price)s, %(shares_after)s, %(filed_on)s,
                       %(market)s, %(currency)s, %(planned)s)
                   ON CONFLICT (accession, line_no) DO NOTHING""",
                trades,
            )


# What each market view means in SQL. Fixed text chosen by key, never text typed by a user.
MARKET_WHERE = {
    "US": "t.market = 'US'",
    "CA": "t.market = 'US' AND i.country = 'CA'",
    "NG": "t.market = 'NG'",
}


def scans(conn) -> set[str]:
    """Every scanned Nigerian notice, read or still waiting."""
    return {r[0] for r in conn.execute(
        "SELECT accession FROM filings WHERE market = 'NG' AND (note LIKE 'scan%' OR note = 'read from a scan')")}


def insider_names(conn, issuer_cik: str) -> list[str]:
    return [r[0] for r in conn.execute("SELECT DISTINCT insider_name FROM trades WHERE issuer_cik = %s", (issuer_cik,))]


# Impossible US prices: some filers type the TOTAL paid in the price-per-share box, which once turned a $25,000 buy
# into $108 million. The test is over $1,000 AND over 20x the company's usual (median) price, so genuinely
# expensive shares like NVR stay in.
USUAL_PRICE = """
    WITH usual AS (
        SELECT issuer_cik, percentile_cont(0.5) WITHIN GROUP (ORDER BY price) AS price
        FROM trades WHERE price > 0
          AND issuer_cik IN (SELECT issuer_cik FROM trades WHERE market = 'US' AND code IN ('P', 'S') AND price > 1000)
        GROUP BY issuer_cik
    )"""
POSSIBLE_PRICE = "t.price > 0 AND NOT (t.market = 'US' AND t.price > 1000 AND t.price > 20 * u.price)"


def open_market_buys(conn, since: str, market: str = "US") -> pd.DataFrame:
    """Open-market purchases (code P) by officers or directors, traded on or after `since`.

    Trades made under a 10b5-1 plan are left out: they were scheduled months earlier.
    """
    sql = f"""{USUAL_PRICE}
        SELECT t.issuer_cik, t.ticker, t.company, t.insider_cik, t.insider_name, t.title, t.is_officer, t.trade_date,
               t.shares, t.price, (t.shares * t.price) AS value, t.currency, t.filed_on, t.accession, f.url
        FROM trades t
        JOIN filings f USING (accession)
        LEFT JOIN issuers i ON i.issuer_cik = t.issuer_cik
        LEFT JOIN usual u ON u.issuer_cik = t.issuer_cik
        WHERE t.code = 'P' AND (t.is_officer OR t.is_director) AND t.trade_date >= %s
          AND t.planned IS NOT TRUE AND {POSSIBLE_PRICE} AND {MARKET_WHERE[market]}
        ORDER BY t.issuer_cik, t.trade_date
    """
    with conn.cursor() as cur:
        cur.execute(sql, (since,))
        cols = [c.name for c in cur.description]
        df = pd.DataFrame(cur.fetchall(), columns=cols)
    if not df.empty:
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        for col in ("shares", "price", "value"):
            df[col] = df[col].astype(float)
    return df


def open_market_sales(conn, issuer_ciks: list[str]) -> pd.DataFrame:
    """Sales (code S) by officers or directors of these companies, scheduled ones included and marked."""
    df = read_df(conn, f"""{USUAL_PRICE}
        SELECT t.issuer_cik, t.insider_cik, t.insider_name, t.title, t.trade_date, t.planned,
               (t.shares * t.price)::float8 AS value, f.url
        FROM trades t
        JOIN filings f USING (accession)
        LEFT JOIN usual u ON u.issuer_cik = t.issuer_cik
        WHERE t.code = 'S' AND (t.is_officer OR t.is_director) AND t.issuer_cik = ANY(%s) AND {POSSIBLE_PRICE}
    """, (issuer_ciks,))
    return df.assign(trade_date=pd.to_datetime(df["trade_date"]))


def save_alerts(conn, alerts: pd.DataFrame) -> int:
    """Insert new clusters. Returns how many were new (already-known ones are skipped)."""
    new = 0
    with conn.transaction():
        for a in alerts.to_dict("records"):
            cur = conn.execute(
                """INSERT INTO alerts (issuer_cik, ticker, company, window_start, window_end,
                       n_insiders, insiders, total_value, currency)
                   VALUES (%(issuer_cik)s, %(ticker)s, %(company)s, %(window_start)s, %(window_end)s,
                       %(n_insiders)s, %(insiders)s, %(total_value)s, %(currency)s)
                   ON CONFLICT (issuer_cik, window_start) DO UPDATE
                       SET window_end = EXCLUDED.window_end, n_insiders = EXCLUDED.n_insiders,
                           insiders = EXCLUDED.insiders, total_value = EXCLUDED.total_value
                   RETURNING (xmax = 0) AS inserted""",
                a,
            )
            # Why xmax = 0: Postgres sets it to 0 only on a fresh insert, not on an update.
            new += cur.fetchone()[0]
    return new


def delete_filing(conn, accession: str) -> None:
    conn.execute("DELETE FROM filings WHERE accession = %s", (accession,))   # its trades go with it


def trade_exists(conn, t: dict) -> bool:
    return conn.execute(
        "SELECT 1 FROM trades WHERE issuer_cik = %(issuer_cik)s AND insider_cik = %(insider_cik)s "
        "AND trade_date = %(trade_date)s AND code = %(code)s AND shares = %(shares)s LIMIT 1", t
    ).fetchone() is not None


def copy_trades(conn, df: pd.DataFrame) -> tuple[int, int]:
    """Load many US trades at once. Filings already stored are left alone.

    Why COPY into a temp table first: COPY is far faster than one INSERT per row, but it cannot
    skip rows that already exist. So we copy to a scratch table, then INSERT ... SELECT the new ones.
    """
    cols = ", ".join(df.columns)
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("CREATE TEMP TABLE incoming (LIKE trades INCLUDING DEFAULTS) ON COMMIT DROP")
        with cur.copy(f"COPY incoming ({cols}) FROM STDIN") as copy:
            for row in df.astype(object).where(df.notna(), None).itertuples(index=False):
                copy.write_row(row)
        cur.execute("DELETE FROM incoming WHERE accession IN (SELECT accession FROM filings)")
        cur.execute(
            """INSERT INTO filings (accession, issuer_cik, filed_on, url)
               SELECT DISTINCT ON (accession) accession, issuer_cik, filed_on,
                      'https://www.sec.gov/Archives/edgar/data/' || issuer_cik || '/' || accession || '.txt'
               FROM incoming"""
        )
        filings = cur.rowcount
        cur.execute(f"INSERT INTO trades ({cols}) SELECT {cols} FROM incoming")
        return filings, cur.rowcount


def issuers_to_look_up(conn, since: str) -> list[str]:
    return [r[0] for r in conn.execute(
        """SELECT DISTINCT t.issuer_cik FROM trades t LEFT JOIN issuers i USING (issuer_cik)
           WHERE t.market = 'US' AND t.code = 'P' AND t.trade_date >= %s AND i.issuer_cik IS NULL""", (since,))]


def save_issuer(conn, cik: str, name: str, country: str | None) -> None:
    conn.execute("INSERT INTO issuers VALUES (%s, %s, %s) ON CONFLICT (issuer_cik) DO UPDATE "
                 "SET name = EXCLUDED.name, country = EXCLUDED.country", (cik, name, country))


def trade_count(conn) -> int:
    return conn.execute("SELECT count(*) FROM trades").fetchone()[0]


def published_trade_count(conn) -> int | None:
    """How many trades existed when the website's list was last rebuilt."""
    row = conn.execute("SELECT trades FROM published ORDER BY at DESC LIMIT 1").fetchone()
    return row[0] if row else None


def latest_list_was_sent(conn) -> bool:
    row = conn.execute("SELECT sent IS NOT NULL FROM published ORDER BY at DESC LIMIT 1").fetchone()
    return bool(row and row[0])


def mark_sent(conn) -> None:
    conn.execute("UPDATE published SET sent = now() WHERE at = (SELECT max(at) FROM published)")


def mark_unsent(conn) -> None:
    """The company facts changed, so the online copy is out of date even though the clusters are the same."""
    conn.execute("UPDATE published SET sent = NULL WHERE at = (SELECT max(at) FROM published)")


def companies_to_check(conn, days: int) -> list[str]:
    """SEC companies in the website's list that were never checked, or not in the last `days` days."""
    return [r[0] for r in conn.execute(
        """SELECT DISTINCT k.issuer_cik FROM clusters k LEFT JOIN companies c USING (issuer_cik)
           WHERE k.issuer_cik IS NOT NULL AND (c.checked_at IS NULL OR c.checked_at < now() - make_interval(days => %s))""",
        (days,))]


def company_known(conn, cik: str) -> tuple[dict | None, list | None]:
    """The report and big owners we already have, so the same documents aren't downloaded again."""
    return conn.execute("SELECT report, owners FROM companies WHERE issuer_cik = %s", (cik,)).fetchone() or (None, None)


def save_company(conn, cik: str, figures: dict | None, report: dict | None, news: dict | None, owners: list) -> None:
    conn.execute("INSERT INTO companies (issuer_cik, figures, report, news, owners) VALUES (%s, %s, %s, %s, %s) ON CONFLICT (issuer_cik) "
                 "DO UPDATE SET figures = EXCLUDED.figures, report = EXCLUDED.report, news = EXCLUDED.news, owners = EXCLUDED.owners, "
                 "checked_at = now()", (cik, figures and Jsonb(figures), report and Jsonb(report), news and Jsonb(news), Jsonb(owners)))


def company_figures(conn) -> list[tuple[str, dict | None, dict | None]]:
    return conn.execute("SELECT issuer_cik, figures, report FROM companies").fetchall()


def save_values(conn, values: dict[str, dict]) -> int:
    """Returns how many changed. If any did, the online copy is out of date."""
    with conn.transaction():
        changed = sum(conn.execute("UPDATE companies SET value = %s WHERE issuer_cik = %s AND value IS DISTINCT FROM %s",
                                   (Jsonb(v), cik, Jsonb(v))).rowcount for cik, v in values.items())
        if changed:
            mark_unsent(conn)
    return changed


def last_filed(conn, market: str):
    return conn.execute("SELECT max(filed_on) FROM filings WHERE market = %s", (market,)).fetchone()[0]


def read_df(conn, sql: str, params=()) -> pd.DataFrame:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
