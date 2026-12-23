# Insider cluster buys

**Markets:** United States · Nigeria · Canada (partial, see below)

Alerts you when several executives or directors of one company buy their own stock on the open market at about the same time.

One insider buying can mean anything. Three or more buying with their own money in the same week is rarer, and it's worth a look. This tool finds those weeks.

**Stack:** Python 3.12 · SEC EDGAR (daily index + Form 4 XML) · pandas · PostgreSQL 17 (Docker) · Streamlit · pytest

It finds things to research. It is not advice to trade.

## How data flows

```
EDGAR daily index ──► edgar.py ──► form4.py ──► db.py ──► Postgres (filings, trades)
  (list of Form 4s)   (download,    (XML → rows)                     │
                       cache, 8/s)                                   ▼
                                    clusters.py ◄── open-market buys (code P, officers/directors)
                                         │
                        ┌────────────────┴───────────────┐
                        ▼                                ▼
                 detect.py → alerts table         app.py (Streamlit)
                 + macOS notification             tune the rules live
```

| File | Job |
|---|---|
| `insider/config.py` | Every setting: rate limit, window days, min insiders, min $ |
| `insider/edgar.py` | Lists a day's Form 4s and downloads each, with the SEC User-Agent and rate limit, cached to `data/cache/` |
| `insider/form4.py` | One filing's XML → one dict per transaction |
| `insider/db.py` | All SQL. Nothing else talks to Postgres |
| `insider/clusters.py` | The cluster rule. `cluster_windows` is **your piece** |
| `insider/ingest.py` | CLI: fetch the last N days into Postgres |
| `insider/detect.py` | CLI: find clusters, save them, alert once each |
| `app.py` | Dashboard |
| `insider/bulk.py` | CLI: load years of US history from the SEC's quarterly files |
| `insider/ngx.py` | Reads one Nigerian insider notice (a PDF) into a trade, or says why it can't |
| `insider/ingest_ngx.py` | CLI: list, download and store Nigerian notices |
| `insider/issuers.py` | CLI: find each company's home country, for the Canada view |
| `db/schema.sql` | Tables: `filings`, `trades`, `alerts`, `issuers` |

## Run it

```bash
cp .env.example .env        # then put your name and email in SEC_USER_AGENT
docker compose up -d        # Postgres on localhost:5434
uv sync                     # Python 3.12 + packages
uv run --env-file .env python -m insider.bulk --from 2023q1    # US history, about 2 minutes
uv run --env-file .env python -m insider.ingest --days 30      # US filings newer than the last quarter
uv run --env-file .env python -m insider.ingest_ngx --days 60  # Nigeria
uv run --env-file .env python -m insider.issuers --days 365    # which US filers are Canadian
uv run --env-file .env python -m insider.detect
uv run --env-file .env streamlit run app.py
uv run pytest
```

The first ingest of 30 days takes roughly 25 minutes (an estimate: about 600 filings a business day at 8 a second). After that, daily runs only fetch the new filings.

## What each market covers, and what it doesn't

| Market | Source | Limits |
|---|---|---|
| United States | SEC quarterly bulk files + EDGAR daily index | Form 4 only; amendments (4/A) are skipped |
| Nigeria | NGX insider notices (PDFs) | Scanned PDFs and unclear forms go to a review list, never guessed |
| Canada | Canadian companies that also report to the US SEC | Companies that file only on SEDI are missing. SEDI blocks automated access, and this project respects that |

Two rules keep the signal honest: trades under a pre-arranged 10b5-1 plan are left out, and "clusters" where
everyone paid one identical price on one day are treated as share sales and hidden by default.

## Form 4 transaction codes worth knowing

| Code | Meaning | Used here? |
|---|---|---|
| **P** | Open-market or private purchase with their own money | **Yes, this is the signal** |
| S | Sale | No |
| A | Grant or award from the company | No: free shares, not a bet |
| M | Option exercise | No: often paired with a sale |
| F | Shares withheld to pay tax | No |
| G | Gift | No |
