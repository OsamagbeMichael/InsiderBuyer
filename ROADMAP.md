# Roadmap

**Goal:** a finished, deployed project that helps land a remote software job. Every stage must end in something a
hiring manager can open or something Osama can explain without notes. Breadth that does neither waits.

**The pitch:** "I built a pipeline that turns insider filings from the US and Nigeria into one searchable signal.
Nigeria only publishes PDFs, so I wrote a reader that checks its own work and refuses to guess."

| # | Stage | Done when | Proves |
|---|---|---|---|
| 1 | US pipeline and dashboard | Done 2026-12-13 | Python, APIs, Postgres |
| 2 | History, Nigeria, Canada (partial), noise filters | Done 2026-12-22 | Messy data, testing, judgement |
| 3 | **`cluster_windows` (Osama's piece)** | 6 of 6 tests pass | You can write the core rule yourself |
| 4 | Public website: Next.js + TypeScript + Tailwind on the same Postgres | Live URL, works on a phone | Full-stack, UI/UX |
| 5 | Deploy: hosted Postgres, a daily scheduled ingest, tests on every push | Runs a week untouched | Cloud, CI/CD |
| 6 | Honest backtest | A write-up with the result, good or bad | Statistics, integrity |
| 7 | AI: read the scanned Nigerian PDFs, checked by the same add-up rule | Review list shrinks, with a measured accuracy | Applied AI with guardrails |
| 8 | Case study, demo video, resume bullets | Posted | Communication |

**Apply for jobs from stage 5 onward.** Don't wait for stage 8.

## Later, only if a real user asks
Email or Telegram alerts, insider scoring, Form 144, 13D/13G, per-company pages for search traffic, a public API.

## Backtest rules (stage 6)
- Start the clock when the public could see the filing, not on the trade date.
- Include companies that were later delisted, or the results will look better than they were.
- Compare with similar-sized companies, not the S&P 500.
- Subtract trading costs.
- Needs a price source for each market. Not chosen yet.

## Open questions
- **NGX terms:** the notices are public, but check NGX's terms before charging for anything built on them.
- **Canada in full:** needs the paid TMX feed, which bans redistribution. Not worth it for a portfolio project.
- **First HoldCo, Oct to Nov 2026:** 13 insiders all paid exactly N90. Find out whether that was an arranged deal.
- **Related companies:** one Nigerian director buying through two firms currently counts as two insiders.
