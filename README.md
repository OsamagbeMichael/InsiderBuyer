# Insider cluster buys

**Markets:** United States · Nigeria · Canada (partial, see below)

Alerts you when several executives or directors of one company buy their own stock on the open market at about the same time.

One insider buying can mean anything. Three or more buying with their own money in the same week is rarer, and it's worth a look. This tool finds those weeks.

**Stack:** Python 3.12 · SEC EDGAR (daily index + Form 4 XML) · pandas · PostgreSQL 17 (Docker) · Streamlit · pytest

It finds things to research. It is not advice to trade. I tested whether clusters predict returns, and the answer is
**not proven**: see [BACKTEST.md](BACKTEST.md).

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
| `insider/clusters.py` | The cluster rule. `cluster_windows` finds the groups, `find_clusters` adds names and totals |
| `insider/ingest.py` | CLI: fetch the last N days into Postgres |
| `insider/detect.py` | CLI: find clusters, save them, alert once each |
| `app.py` | Dashboard |
| `insider/bulk.py` | CLI: load years of US history from the SEC's quarterly files |
| `insider/ngx.py` | Reads one Nigerian insider notice (a PDF) into a trade, or says why it can't |
| `insider/ingest_ngx.py` | CLI: list, download and store Nigerian notices |
| `insider/scan.py` | Scanned notices: an AI model reads the picture, then plain rules decide whether to believe it |
| `insider/prices.py` | CLI: download free SEC price files and share counts |
| `insider/backtest.py` | CLI: do clusters beat similar companies? |
| `insider/publish.py` | CLI: rebuild the `clusters` table the website reads |
| `insider/facts.py` | Facts about one cluster: buyers' roles, who sold, how far the price had fallen |
| `insider/companies.py` | CLI: each company's sales, profit, cash and debts, and its list of risks, from its SEC reports |
| `insider/send.py` | CLI: copy the clusters and companies to the online database. US and Canada only |
| `insider/update.py` | CLI: the one to run. Checks every source, stores what is new, rebuilds only if something changed |
| `web/` | The public website |
| `insider/issuers.py` | CLI: find each company's home country, for the Canada view |
| `db/schema.sql` | Tables: `filings`, `trades`, `alerts`, `issuers` |
| `db/clusters.sql` | The two tables the website reads: `clusters` and `companies` |
| `.github/workflows/tests.yml` | Runs every test and builds the site on each push |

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
uv run --env-file .env python -m insider.prices      # SEC price files, for the price falls
uv run --env-file .env python -m insider.publish     # work out the clusters for the website
uv run --env-file .env python -m insider.companies   # look up each company's own reports
uv run --env-file .env streamlit run app.py          # private dashboard, all the raw data
uv run pytest
```

The first ingest of 30 days takes roughly 25 minutes (an estimate: about 600 filings a business day at 8 a second). After that, daily runs only fetch the new filings.

### Keeping it up to date

```bash
uv run --env-file .env python -m insider.update
```

I found no way to be notified by either source, so this asks each one "anything new?" and stops there if not. That makes it cheap to
run every hour. The SEC publishes its full list of filings once each business night, so US data moves at most once a day. Nigerian
notices are picked up within the hour. An advisory lock stops two copies running at once, one failing source doesn't
hold back the other, and an update cut off before publishing is finished by the next one.

### The public website

```bash
cd web
cp .env.example .env.local   # then put in the same database address as ../.env
npm install
npm run dev                  # http://localhost:3030
npm test
```

Next.js, TypeScript and Tailwind in `web/`. It reads two tables: `clusters`, which `insider.publish` rebuilds, and
`companies`, which `insider.companies` fills. Each company is checked again once a week. Python owns the
rule and the website only displays the result, so the rule is never written twice. The look is described in `web/DESIGN.md`.

To put it online, follow [DEPLOY.md](DEPLOY.md). Nigeria is left out online: the exchange's terms need written permission first.

## What each market covers, and what it doesn't

| Market | Source | Limits |
|---|---|---|
| United States | SEC quarterly bulk files + EDGAR daily index | Form 4 only; amendments (4/A) are skipped |
| Nigeria | NGX insider notices (PDFs) | Scans are read on a Mac only. Anything unclear goes to a review list, never guessed |
| Canada | Canadian companies that also report to the US SEC | Companies that file only on SEDI are missing. SEDI blocks automated access, and this project respects that |

**Nigerian accuracy (checked 2026-12-24):** 32 random accepted notices were compared with their PDFs, read by a second PDF
engine. Name, share count, first trade date and buy/sell matched in 32 of 32. One stated price was wrong in the form
itself, and the reader now sends that case to review. This is a small sample of accepted notices, not a guarantee.
Only the board, chiefs, heads of department and general managers count towards a Nigerian cluster. Plain managers and officers,
assistants, relatives and companies owned by an insider don't (`roles` in `insider/ngx.py`).

### Reading scanned notices
469 notices are pictures with no text. Apple's Vision model, which runs on the Mac for free, turns each one into words. The code then
rebuilds the table and applies the usual rules plus one more: the share count and price must each be printed in two places and agree.
264 of the 469 now pass. The other 205 stay in review.

**Scan accuracy (checked 2026-12-26):** 200 notices with known answers were made to look like bad scans and read
again. 153 were accepted. Shares, price, date and buy/sell were right in all 153, and 2 names were one letter off. An earlier version
let one wrong price through (3.96 read as 3.9), so a single price must now match exactly.
I also compared 36 real scans with the page by eye. The first 18 showed two mistakes (a misread date, and a sale marked as a share
award). Both were fixed, and the next 18 showed none, though some pages were cut off in that check. All 14 scans behind the three new
clusters were compared in full and match. The layout rules were tuned on some of the same notices, so expect new layouts to do worse.
On a computer that isn't a Mac, scans go to review.

Two rules keep the signal honest: trades under a pre-arranged 10b5-1 plan are left out, and "clusters" where
everyone paid one identical price on one day are treated as share sales and hidden by default.

## Form 4 transaction codes worth knowing

| Code | Meaning | Used here? |
|---|---|---|
| **P** | Open-market or private purchase with their own money | **Yes, this is the signal** |
| S | Sale | Not for clusters. Shown beside them as "Was anyone selling?" |
| A | Grant or award from the company | No: free shares, not a bet |
| M | Option exercise | No: often paired with a sale |
| F | Shares withheld to pay tax | No |
| G | Gift | No |
