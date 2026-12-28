"""Find where each company is based, so Canadian companies inside US data can be shown on their own.

    uv run --env-file .env python -m insider.issuers --days 365

Why not SEDI, Canada's own insider site? It blocks automated clients, and we respect that.
Many Canadian companies also report to the US SEC, which is open. So the Canada view is real
but partial: companies that only file in Canada are missing, and the dashboard says so.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor

from insider import db, edgar
from insider.clusters import since_date

# SEC codes: A0 to A9 are provinces, B0 is Yukon, Z4 is "Canada (federal level)".
CANADA = {f"A{n}" for n in range(10)} | {"B0", "Z4"}


def country_of(submission: dict) -> str | None:
    """Country of the head office. Falls back to where the company is incorporated."""
    office = (submission.get("addresses") or {}).get("business") or {}
    code = office.get("stateOrCountry") or office.get("countryCode") or submission.get("stateOfIncorporation")
    if not code:
        return None
    if code in CANADA:
        return "CA"
    return "US" if code.isalpha() and len(code) == 2 else code


def lookup(cik: str) -> tuple[str, str, str | None] | None:
    r = edgar._get(f"https://data.sec.gov/submissions/CIK{cik.zfill(10)}.json")
    if r is None:
        return None
    data = r.json()
    return cik, data["name"], country_of(data)


def look_up_new(conn, days: int = 365) -> int:
    """Look up companies we have no country for yet. Returns how many there were."""
    ciks = db.issuers_to_look_up(conn, since_date(days))
    with ThreadPoolExecutor(max_workers=6) as pool:
        for found in pool.map(lookup, ciks):
            if found:
                db.save_issuer(conn, *found)
    return len(ciks)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=365, help="companies with insider buys in this many days")
    args = parser.parse_args()
    with db.connect() as conn:
        db.init_schema(conn)
        print(f"{look_up_new(conn, args.days)} companies looked up")
        for row in conn.execute("SELECT coalesce(country, '?'), count(*) FROM issuers GROUP BY 1 ORDER BY 2 DESC LIMIT 5"):
            print(*row)


if __name__ == "__main__":
    main()
