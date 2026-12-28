# Roadmap

**Goal:** a finished, deployed project that helps land a remote software job. Every stage must end in something a
hiring manager can open or something Osama can explain without notes. Breadth that does neither waits.

**The pitch:** "I built a pipeline that turns insider filings from the US and Nigeria into one searchable signal.
Nigeria only publishes PDFs, so I wrote a reader that checks its own work and refuses to guess."

| # | Stage | Done when | Proves |
|---|---|---|---|
| 1 | US pipeline and dashboard | Done 2026-12-13 | Python, APIs, Postgres |
| 2 | History, Nigeria, Canada (partial), noise filters | Done 2026-12-22 | Messy data, testing, judgement |
| 3 | **`cluster_windows`** (2026-12-24) | Done: 6 of 6 tests pass. Osama can explain it without notes | You understand the core rule |
| 4 | Public website: Next.js + TypeScript + Tailwind (`web/`) | Redesigned as the skyline and the folder, runs locally (2026-12-26). Next: show it to 3 people, fix what confuses them | Full-stack, motion, UI/UX |
| 5 | Deploy: hosted Postgres holding only the `clusters` table (about 2 MB), `insider.update` on a schedule (works locally, hourly, since 2026-12-26), tests on every push | Ready 2026-12-26: follow `DEPLOY.md`. Done when it runs a week untouched | Cloud, CI/CD |
| 6 | Honest backtest | Done 2026-12-26: not proven (`BACKTEST.md`) | Statistics, integrity |
| 7 | AI: read the scanned Nigerian PDFs, checked by the same add-up rule | Done 2026-12-26: 264 of 469 scans read, accuracy in the README | Applied AI with guardrails |
| 8 | Case study, demo video, resume bullets | Posted | Communication |

**Apply for jobs from stage 5 onward.** Don't wait for stage 8.

## Built 2026-12-27: what to check on each company page
Facts only, never a score or "buy this". Any signal that claims to predict prices gets its rules written before it is tested.

| Question on the page | Where the answer comes from |
|---|---|
| Who bought? | Job titles in the filings |
| Had the price fallen? | SEC fails-to-deliver files. The SEC allows its data to be copied and passed on, with credit |
| Was anyone selling? | Sales in the filings, 30 days either side, with scheduled sales marked |
| Is the company healthy? | The company's own reports to the SEC |
| Is it running out of money? | The same reports: cash against the last 12 months of use |
| What could go wrong? | A link to the risk section of the latest annual report |

US and Canada get all six. Nigeria gets the first and third.

## Later, only if a real user asks
Email or Telegram alerts, insider scoring, Form 144, 13D/13G, per-company pages for search traffic, a public API.

## Backtest rules (stage 6)
- Start the clock when the public could see the filing, not on the trade date.
- Include companies that were later delisted, or the results will look better than they were.
- Compare with similar-sized companies, not the S&P 500.
- Subtract trading costs.
- **Price source (US and Canada):** the SEC's free fails-to-deliver files. They carry a closing price for thousands of stocks a day, including companies that later died. Not every stock appears every day.
- **Nigeria is left out:** 21 clusters is too few to prove anything, and there is no free price history that keeps dead companies.

Written on 2026-12-26, **before** seeing any result, so the test can't be adjusted to flatter the answer:
- **Main question:** six months after the third insider's purchase becomes public, has the stock beaten the average company of the same size over the same days?
- **Buy** at the first price at least one trading day after that filing. **Sell** 182 days later. Also shown: 30, 91 and 365 days.
- **Same size:** one of ten groups by market value (price times shares outstanding).
- **Left out:** stocks under $1. **Cost:** 1% for buying and selling together (an estimate).
- A single stock's return is capped at +300% on both sides, so one freak can't decide the answer.
- If a company stops trading, its last known price counts as the sale.
- **Certainty:** redraw whole months at random 5,000 times and take the middle 95%. If that range includes zero, the answer is "not proven".
- **Second question:** do clusters beat a lone insider buying? That is the real claim of this project.

## Open questions
- **NGX terms (read 2026-12-26):** no automated collection and no republishing without written permission. `ONLINE_MARKETS` turns Nigeria on or off online.
- **Canada in full:** needs the paid TMX feed, which bans redistribution. Not worth it for a portfolio project.
- **First HoldCo, Oct to Nov 2026:** 13 insiders all paid exactly N90. Find out whether that was an arranged deal.
- **Related companies:** one Nigerian director buying through two firms currently counts as two insiders.
