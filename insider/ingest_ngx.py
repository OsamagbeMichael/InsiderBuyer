"""Nigeria: read the exchange's list of insider notices, download each PDF, store what we can trust.

    uv run --env-file .env python -m insider.ingest_ngx --days 60
"""
import argparse
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import requests

from insider import config, db, ngx, scan

HOST = "https://doclib.ngxgroup.com/"
FEED = HOST + "_api/Web/Lists/GetByTitle('XFinancial_News')/items"
HEADERS = {"User-Agent": "insider-clusters (research project)"}


def notices(since: date) -> list[dict]:
    """Every insider notice published since a date, newest first."""
    params = {
        "$filter": f"Type_of_Submission eq 'DirectorsDealings' and Created ge datetime'{since}T00:00:00Z'",
        "$select": "Id,URL,Created,CompanyName,CompanySymbol", "$orderby": "Created desc", "$top": "500",
    }
    url, out = FEED, []
    while url:
        r = requests.get(url, params=params, headers=HEADERS | {"Accept": "application/json;odata=verbose"}, timeout=60)
        r.raise_for_status()
        page = r.json()["d"]
        out += page["results"]
        url, params = page.get("__next"), None   # the next link already carries the filters
    return out


def fetch_pdf(notice: dict) -> bytes | None:
    url = notice["URL"]["Url"]
    if not url.startswith(HOST):   # only ever download from the exchange itself
        return None
    cached = config.ROOT / "data" / "ngx" / f"{notice['Id']}.pdf"
    if cached.exists():
        return cached.read_bytes()
    for attempt in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=30)
            if r.ok:
                cached.parent.mkdir(parents=True, exist_ok=True)
                cached.write_bytes(r.content)
                return r.content
            if r.status_code == 404:
                return None
        except requests.RequestException:
            pass
        time.sleep(2 ** attempt)
    return None


def read(conn, data: bytes, accession: str, symbol: str, company: str, filed: date) -> tuple[dict, str | None]:
    """(the trade, a note). A normal PDF is read directly; a scan goes to the AI reader first."""
    text = ngx.pdf_text(data)
    if len(text.strip()) >= ngx.MIN_TEXT:
        return ngx.parse(text, accession, symbol, company, filed), None
    trade = scan.parse(scan.read_text(data, accession), accession, symbol, company, filed)
    if known := scan.same_person(trade["insider_name"], db.insider_names(conn, trade["issuer_cik"])):
        trade |= {"insider_name": known, "insider_cik": ngx.person_key(known)}
    return trade, "read from a scan"


def ingest(conn, since: date, reread: bool = False, scans: bool = False) -> int:
    """Store every notice published since a date that we don't have yet. Returns how many were new.
    reread: read everything again. scans: read only the scanned ones again."""
    tally, reasons = Counter(), Counter()
    known = set() if reread else db.known_accessions(conn)
    if scans:
        known -= db.scans(conn)
    todo = [n for n in notices(since) if f"NGX-{n['Id']}" not in known]
    todo.reverse()   # oldest first, so a re-upload is the one marked duplicate
    with ThreadPoolExecutor(max_workers=3) as pool:   # small site: be gentle
        for notice, data in zip(todo, pool.map(fetch_pdf, todo)):
            accession, symbol = f"NGX-{notice['Id']}", notice["CompanySymbol"]
            if (reread or scans) and data is not None:
                db.delete_filing(conn, accession)
            filed = ngx.created_date(notice["Created"])
            if data is None:
                tally["download failed"] += 1   # not saved, so the next run tries again
                continue
            trades, status, note = [], "ok", None
            try:
                trade, note = read(conn, data, accession, symbol, notice["CompanyName"], filed)
                if db.trade_exists(conn, trade):
                    status, note = "duplicate", "same person, day and size already stored"
                else:
                    trades = [trade]
            except scan.ReaderBusy:
                tally["reader failed"] += 1   # the Mac's fault, not the notice's: keep it on the list
                status, note = "review", ngx.SCANNED
            except ngx.NeedsReview as err:
                status, note = "review", str(err)
            except Exception as err:   # a broken PDF must not stop the run
                status, note = "review", f"unreadable PDF: {type(err).__name__}"
            db.save_filing(conn, accession, f"NG:{symbol}", filed.isoformat(), notice["URL"]["Url"],
                           trades, market="NG", status=status, note=note)
            tally[status] += 1
            if status == "review":
                reasons[note.split(":")[0]] += 1
    if todo:
        print(f"{len(todo)} new notices:", dict(tally))
        for reason, n in reasons.most_common(8):
            print(f"  review {n:>4}  {reason}")
    return len(todo)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=60)
    parser.add_argument("--reread", action="store_true",
                        help="read every stored notice again from the saved PDFs, after improving the reader")
    parser.add_argument("--scans", action="store_true", help="read the scanned notices again, after improving the reader")
    args = parser.parse_args()
    with db.connect() as conn:
        db.init_schema(conn)
        if not ingest(conn, date.today() - timedelta(days=args.days), args.reread, args.scans):
            print("Nothing new.")


if __name__ == "__main__":
    main()
