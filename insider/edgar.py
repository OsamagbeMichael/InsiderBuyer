"""Talk to SEC EDGAR: list a day's Form 4 filings, then download each one.

EDGAR publishes one index file per business day:
  https://www.sec.gov/Archives/edgar/daily-index/2026/QTR4/form.20261204.idx
Each line is: form type, company, CIK, date filed, path to the filing.
"""
import threading
import time
from datetime import date

import requests

from insider import config

BASE = "https://www.sec.gov/Archives/"

_session = requests.Session()
_last_request = 0.0
_lock = threading.Lock()  # several threads download at once; only one may book the next time slot


def _get(url: str) -> requests.Response | None:
    """GET with the SEC rate limit and User-Agent. Returns None if missing or still failing after retries."""
    global _last_request
    if not config.SEC_USER_AGENT:
        raise SystemExit("Set SEC_USER_AGENT in .env first (see .env.example).")

    # Why: each call books the next free time slot 1/8 s after the previous one, then sleeps
    # until it. Threads overlap their waiting for SEC's reply, but never start more than 8 a second.
    with _lock:
        slot = max(time.monotonic(), _last_request + 1 / config.REQUESTS_PER_SECOND)
        _last_request = slot
    time.sleep(max(0.0, slot - time.monotonic()))

    # Why retries: SEC sometimes answers 429/5xx or drops a connection. Waiting 2, 4, 8 s and
    # trying again fixes almost all of them. After that we skip the file instead of crashing the run.
    for attempt in range(4):
        try:
            r = _session.get(url, headers={"User-Agent": config.SEC_USER_AGENT}, timeout=30)
        except requests.RequestException:
            r = None
        if r is not None and r.status_code in (403, 404):  # 403 = no index that day (weekend, holiday)
            return None
        if r is not None and r.ok:
            return r
        if attempt < 3:
            time.sleep(2 ** (attempt + 1))
    print(f"  gave up on {url}")
    return None


def daily_form4_paths(day: date) -> list[str]:
    """Paths of every Form 4 filed on `day`, e.g. 'edgar/data/1555279/0001836988-26-000033.txt'."""
    quarter = (day.month - 1) // 3 + 1
    url = f"{BASE}edgar/daily-index/{day.year}/QTR{quarter}/form.{day:%Y%m%d}.idx"
    r = _get(url)
    if r is None:
        return []

    paths = []
    for line in r.text.splitlines():
        # Form type is the first column. "4/A" (amendments) are skipped on purpose.
        if line.startswith("4 ") and line.rstrip().endswith(".txt"):
            paths.append(line.split()[-1])
    # EDGAR lists each filing twice: under the company and under the insider. Same file, two paths.
    # Keying by the filing number keeps one of each, which halves the downloads.
    return list({p.rsplit("/", 1)[-1]: p for p in paths}.values())


def fetch_filing(path: str) -> str | None:
    """Text of one filing, from the disk cache if we already have it."""
    cached = config.CACHE_DIR / path.replace("/", "_")
    if cached.exists():
        return cached.read_text()
    r = _get(BASE + path)
    if r is None:
        return None
    cached.parent.mkdir(parents=True, exist_ok=True)
    cached.write_text(r.text)
    return r.text
