# Insider clusters

**Live site: https://insiderbuyer-web.vercel.app**

Finds companies where several directors or executives bought their own company's shares in the same week.

One insider buying can mean anything. Three or more buying with their own money within seven days is rarer, and worth a look.

**Markets:** United States · Nigeria · Canada (partial, see below), from January 2023

**What the site shows for each company**
- Who bought, when, how much and at what price, with a link to every official filing
- Who sold around the same time
- Which buyers do this every year, so a routine isn't mistaken for a signal
- For US-listed companies, when the data is good enough: what the price had done, whether it looks cheap or expensive, sales, profit,
  cash and debts, how reliably it makes money, how long the cash could last, recent announcements, investors who own 5% or more, and
  the risk section of its annual report
- A search by company name or ticker, across every country
- A watchlist kept in the visitor's own browser, with no account

Short interest is a link, not a number: FINRA's terms don't allow copying it.

It finds things to research. It is not advice to trade. The project tests whether clusters predict returns, and the answer is
**not proven**: see [BACKTEST.md](BACKTEST.md).

**Stack**
- **Data:** Python 3.12, pandas, PostgreSQL 17 in Docker, Apple Vision for scanned PDFs
- **Website:** Next.js 16, TypeScript, Tailwind CSS, Neon (PostgreSQL) and Vercel
- **Checks:** pytest, Vitest and GitHub Actions
- **Private dashboard:** Streamlit

## How data flows

```
SEC filings (US, Canada)  ─┐
                           ├─►  Python  ──►  PostgreSQL on this computer  ──►  find the clusters
Nigerian notices (PDFs)   ─┘   (read and       (every filing and trade)              │
                                check)                                               │
                              ┌───────────────────────────┬──────────────────────────┤
                              ▼                           ▼                          ▼
                    detect.py: a new-cluster     app.py: private           publish.py, companies.py,
                    alert on this computer       dashboard                 send.py: two finished tables
                                                                                     │
                                                                                     ▼
                                                                      Neon ──► website on Vercel
                                                                      (the site's login can only read)
```

| File | Job |
|---|---|
| `insider/config.py` | Every setting: rate limit, window days, min insiders, min $ |
| `insider/edgar.py` | Lists a day's Form 4s and downloads each, with the SEC User-Agent and rate limit, cached to `data/cache/` |
| `insider/form4.py` | One filing's XML → one dict per transaction |
| `insider/db.py` | Nearly all the SQL on the Python side |
| `insider/clusters.py` | The cluster rule. `cluster_windows` finds the groups, `find_clusters` adds names and totals |
| `insider/ingest.py` | CLI: fetch the last N days into Postgres |
| `insider/detect.py` | CLI: find clusters, save them, alert once each |
| `app.py` | Private dashboard |
| `insider/bulk.py` | CLI: load years of US history from the SEC's quarterly files |
| `insider/ngx.py` | Reads one Nigerian insider notice (a PDF) into a trade, or says why it can't |
| `insider/ingest_ngx.py` | CLI: list, download and store Nigerian notices |
| `insider/scan.py` | Scanned notices: an AI model reads the picture, then plain rules decide whether to believe it |
| `insider/prices.py` | CLI: download free SEC price files and share counts |
| `insider/backtest.py` | CLI: do clusters beat similar companies? |
| `insider/publish.py` | CLI: rebuild the `clusters` table the website reads |
| `insider/facts.py` | Facts about one cluster: buyers' roles, who buys every year, who sold, what the price had done |
| `insider/companies.py` | CLI: each company's sales, profit, cash and debts, and its list of risks, from its SEC reports |
| `insider/news.py` | What a company announced lately (8-K filings) and who owns 5% or more (Schedules 13D and 13G) |
| `insider/value.py` | CLI: price against profit, sales and net worth, compared with the typical (median) company in the list |
| `insider/send.py` | CLI: copy the clusters and companies to the online database, for the countries in `ONLINE_MARKETS` |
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

Neither source was found to offer a way to be notified, so this asks each one "anything new?" and stops there if not. That makes it cheap to
run every hour, but nothing runs it on its own: the live site is as fresh as the last update. The SEC publishes its full list of filings once each business night, so US data moves at most once a day. Nigerian
notices can arrive at any time. An advisory lock stops two copies running at once, one failing source doesn't
hold back the other, and an update cut off before publishing is finished by the next one.

### The website on your own computer

```bash
cd web
cp .env.example .env.local   # then put in the same database address as ../.env
npm install
npm run dev                  # http://localhost:3030
npm test
```

Next.js, TypeScript and Tailwind in `web/`. It reads two tables: `clusters`, which `insider.publish` rebuilds, and
`companies`, which `insider.companies` fills. An update checks a company again if its last check is over a week old. Python owns the
rule and the website only displays the result, so the rule is never written twice. The look is described in `web/DESIGN.md`.

To put your own copy online, follow [DEPLOY.md](DEPLOY.md). `ONLINE_MARKETS` in `.env` picks the countries shown.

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
On 2026-12-26, 264 of the 469 passed and 205 stayed in review. Passed notices that repeat one already stored are not counted twice.

**Scan accuracy (checked 2026-12-26):** 200 notices with known answers were made to look like bad scans and read
again. 153 were accepted. Shares, price, date and buy/sell were right in all 153, and 2 names were one letter off. An earlier version
let one wrong price through (3.96 read as 3.9), so a single price must now match exactly.
A further 36 real scans were compared with the page by eye. The first 18 showed two mistakes (a misread date, and a sale marked as a share
award). Both were fixed, and the next 18 showed none, though some pages were cut off in that check. All 14 scans behind the three clusters
that scans added were compared in full and match. The layout rules were tuned on some of the same notices, so expect new layouts to do worse.
On a computer that isn't a Mac, scans go to review.

Two rules keep the signal honest: trades under a pre-arranged 10b5-1 plan are left out, and "clusters" where
everyone paid one identical price on one day are treated as the company selling new shares. The website leaves them out, and the dashboard hides them by default.

## Form 4 transaction codes worth knowing

| Code | Meaning | Used here? |
|---|---|---|
| **P** | Open-market or private purchase with their own money | **Yes, this is the signal** |
| S | Sale | Not for clusters. Shown beside them as "Was anyone selling?" |
| A | Grant or award from the company | No: free shares, not a bet |
| M | Option exercise | No: often paired with a sale |
| F | Shares withheld to pay tax | No |
| G | Gift | No |
