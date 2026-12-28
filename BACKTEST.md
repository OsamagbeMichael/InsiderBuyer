# Do insider clusters predict anything?

**Short answer: not proven.** Six months after a cluster became public, the average stock had done 1.2 percentage points *worse* than
similar-sized companies, after costs. The uncertainty runs from 5.1 worse to 2.6 better, so it can't be told apart from zero.

Run on 2026-12-26 on US and US-listed Canadian clusters since January 2023. For research. This is not investment advice.

## Result

| Held for | Clusters tested | Stock | Similar companies | Difference after costs | 95% range | Beat similar companies |
|---|---|---|---|---|---|---|
| 30 days | 888 | +2.3% | +1.7% | -0.3 | -1.6 to +0.8 | 42% |
| 91 days | 855 | +4.2% | +4.1% | -0.8 | -3.6 to +2.0 | 43% |
| **182 days (main test)** | **809** | **+5.1%** | **+5.3%** | **-1.2** | **-5.1 to +2.6** | **43%** |
| 365 days | 653 | +10.7% | +12.1% | -2.4 | -8.1 to +3.0 | 40% |

**Do clusters beat a lone insider buying?** No sign of it. Lone buyers: -0.4 at 182 days (range -2.2 to +1.3, 3,852 purchases).

## How it was tested
The rules were written in `ROADMAP.md` before the first run, so they couldn't be adjusted to flatter the answer.

- **Buy** one trading day after the third insider's filing, when anyone could have known. **Sell** 182 days later.
- **Compare** with the average company in the same one of ten size groups, over the same days.
- **Cost:** 1% for buying and selling together (an estimate). Stocks under $1 are left out. Gains are capped at +300%.
- **Dead companies count.** If a stock stops trading, it is sold at its last known price.
- **The range** redraws whole months at random 5,000 times, because clusters bunch together in bad months.

Prices come from the SEC's fails-to-deliver files: free, and they keep companies that later died.

## What was changed after the first run
One data problem: some companies had two share classes mixed into one price line. Fixing it left the main result at -1.2.
No rule was changed.

## Extra checks (182 days)
- **Prices are right:** the price we buy at is within half to double what the insiders paid in 99.3% of cases.
- **Waiting longer for a price** (45 days instead of 14) tests 958 clusters and gives +0.3 (range -3.9 to +4.4). Same conclusion.
- **Without the +300% cap:** -2.0 (range -6.2 to +2.1). Same conclusion.
- **Slices:** 4 or more insiders, each year, small companies and one cluster per company all include zero. Larger companies did worse
  (-4.5, range -8.4 to -0.3). With this many slices, one is likely to stand out by luck, so treat it as a question, not a finding.

## Limits
- 371 of the 1,180 clusters old enough for the main test couldn't be used: no known size (120), no price near the day (104), no price
  at the end (89), under $1 (41), or no price history (17). They may have behaved differently.
- The price files skip days, so buying and selling can land up to two weeks late.
- Splits are worked out from share IDs and share counts, not from an official list. Some may be wrong.
- Dividends are not included, for either side.
- Under four years of data. A small real effect could be hiding inside the range.
- Nigeria is not tested: 24 clusters is too few, and there is no free price history that keeps dead companies.

Run it again: `uv run --env-file .env python -m insider.prices`, then `uv run --env-file .env python -m insider.backtest`.
