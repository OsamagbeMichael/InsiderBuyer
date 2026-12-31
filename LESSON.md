# LESSON: Insider cluster buys

Your first Python data pipeline: an API → parse → database → analysis → dashboard. This shape covers most data jobs, so learn it once here.

## 1. The idea in one paragraph

US company insiders (officers, directors, 10% owners) must report every trade in their own company's stock to the SEC within 2 business days. The report is a **Form 4**. Most Form 4s are noise: grants, option exercises, sales for tax. The signal is code **P**, a purchase on the open market with their own money. One P is a hunch. Three different insiders filing a P in the same week is a **cluster**, and that's what this tool alerts on.

## 2. Design: why it's built this way

| Decision | Why |
|---|---|
| **The daily index, not a paid API** | EDGAR is free and is the source. One file a day lists every filing, so we never have to crawl. |
| **8 requests a second, sleeping between calls** | SEC blocks clients that go over 10 a second. Staying under it is cheaper than retrying. |
| **A disk cache (`data/cache/`)** | Downloading is the slow part. With the cache, a re-run after a parser bug costs seconds, not 45 minutes. |
| **A `filings` table separate from `trades`** | Some filings have no trade lines we keep. Recording every filing we read lets ingest skip it next time either way. |
| **`(accession, line_no)` as the trades key, `ON CONFLICT DO NOTHING`** | Running ingest twice can never duplicate a trade. This property is called *idempotent*: safe to repeat. |
| **All SQL lives in `db.py`** | If you switch databases, or a column changes, there's one file to edit. |
| **pandas for grouping, plain Python for the rule** | pandas is great at "filter, group by company, sum". A loop over dates is easier to read and test in plain Python. |
| **The `alerts` table remembers `notified`** | Otherwise every run would alert you about the same cluster again. |
| **Rules in `config.py` and in sidebar sliders** | "Same time" is a judgement call. You can test 5 days against 14 without editing code. |

## 3. Code walk (read in this order)

1. **`db/schema.sql`**: three tables. Read the comments. Notice the partial index `WHERE code = 'P'`: it only indexes buys, the one kind of row we query.
2. **`insider/edgar.py`**: `_get` is the only function that touches the network. `daily_form4_paths` reads the index, and `line.split()[-1]` takes the last column (the path).
3. **`insider/form4.py`**: `_text` handles Form 4's habit of wrapping every value in `<value>`. `parse` returns a list of plain dicts, which are easy to test and easy to insert.
4. **`insider/db.py`**: `executemany` with `%(name)s` placeholders. Never build SQL with f-strings: placeholders stop SQL injection.
5. **`insider/clusters.py`**: `find_clusters` filters by dollar value, runs `groupby("issuer_cik")`, calls **your** `cluster_windows`, then builds one summary row per cluster.
6. **`insider/detect.py`** and **`app.py`**: two front doors onto the same `find_clusters`.

## 4. The heart of it: `cluster_windows`

Added 2026-12-24. **You own it once you can explain it.** Picture buys as cards, oldest first, and a finger on one card.

| Code | In plain words |
|---|---|
| `i = 0` | Put your finger on the first card |
| `while i < len(buys)` | Keep going until the cards run out |
| `last_day = start + timedelta(days=window_days)` | The limit: first buy plus 7 days |
| `window = [buy for buy in buys[i:] if buy[0] <= last_day]` | Pick up every card up to and including the limit |
| `insiders = {insider for _, insider in window}` | Count people, not purchases: a set drops repeats |
| `i += len(window)` | Cluster found: jump past the cards you used |
| `i += 1` | No cluster: move one card along |

**Mission:** change `i += len(window)` to `i += 1` and run `uv run pytest tests/test_clusters.py`. All 6 tests still pass, yet the code is now wrong. Write a seventh test that catches it, then put the line back. *Hint:* try four different people buying on four days in a row. How many clusters should that be?

**Known limit:** it starts from the earliest buy, so for `Jan 1 A, Jan 3 B, Jan 9 C, Jan 10 D` it finds `B, C, D`, because A, B, C don't fit in 7 days.

**Bug found by looking at the results (2026-12-24):** the code passed every test, but two tiny companies showed $454M and $142M of buying. The filers had typed the total into the price box. Tests check your logic. Only looking at the output checks your data.

## 5. Rebuild missions (easiest first)

Each mission gets a fresh file in `Practise/`. No peeking at this project until you've checked your result.

1. **Read one Form 4.** Open `tests/fixtures/form4_sale.txt`. With only `re` and `xml.etree.ElementTree`, print the ticker, the insider's name and every transaction code.
   *Check:* `MASS`, `Brown Christopher D.`, and an `S`.
2. **Fetch a day's index.** Use `requests` with a User-Agent to download `form.20261204.idx` and count the lines that start with `"4 "`.
   *Check:* 1,085 (measured 2026-12-13).
3. **Make it idempotent.** Create a `trades` table in Postgres, insert the same 3 rows twice with `ON CONFLICT DO NOTHING`, then `SELECT count(*)`.
   *Check:* 3, not 6.
4. **pandas groupby.** From the dashboard's buys, compute the total dollars bought per company and list the top 5 with `groupby` + `sum` + `sort_values`.
   *Check:* compare with the "All open-market buys" table, sorted by value.
5. **A Streamlit slider.** Build a 15-line app with one `st.slider` for minimum dollars that filters a DataFrame and shows `st.metric` with the row count.
   *Check:* moving the slider changes the number with no page reload.

## 6. Where to take it next

- Run it daily: a `launchd` job or cron at 7 pm running ingest then detect.
- Score clusters: CEO or CFO buys weigh more, so do buys that are big compared with the shares they already hold (`shares / shares_after`).
- Filter out IPO and private-placement buys. The biggest cluster in the first run (WWB, $69.8M on one day, measured 2026-12-13) is venture funds with board seats buying in a placement. That's code P too, but it isn't the same signal. A clue: one price for everyone, all on one day.
- Add price after the cluster (e.g. 30-day return) to test whether clusters actually led anywhere. That's the honest backtest.

## 7. Stage 2 (2026-12-22): three markets and years of history

**What was added:** SEC bulk history, the Nigerian PDF reader, the Canadian view, and two noise filters.

| Decision | Why |
|---|---|
| **One `trades` table with a `market` column, not one table per country** | The cluster rule is the same everywhere. New market = new reader, nothing else changes. This is the *adapter* idea. |
| **`NeedsReview` instead of a best guess** | A wrong number looks exactly like a right one. A visible gap is safer than a hidden error. |
| **Lines must add up to the stated total** | The form contains its own answer key. This one check caught page footers being counted as shares. |
| **`COPY` into a temp table, then `INSERT ... SELECT`** | COPY is the fast lane into Postgres but can't skip duplicates, so it lands in a scratch table first. |
| **A lock and a stored hash in `init_schema`** | Two programs changed the schema at once and deadlocked. Now one goes at a time, and the others skip. |
| **Not scraping SEDI** | It blocks bots. Finding a permitted source, and saying what's missing, is the professional answer. |

**Read in this order:** `ngx.py` (`parse`, top to bottom) → `tests/test_ngx.py` → `bulk.py` (`to_trades`) → `db.copy_trades`.

**Interview questions this project prepares you for** (answer aloud, with the code closed):
1. Your parser meets a layout it has never seen. What happens?
2. How do you know the Nigerian numbers are right?
3. What happens if the ingest crashes halfway, or runs twice?
4. Why did two programs deadlock, and how did you fix it?
5. Seven insiders bought First HoldCo in one week. Why don't you call that a clean signal?

**Extra mission:** in a fresh file, write `person_key(name)` so "OKPALA CHIBUZOR" and "Mr. Chibuzor Okpala" give the same key.
*Check:* `uv run pytest tests/test_ngx.py -k same_person`.

## 8. Stage 4 (2026-12-24): checking the PDFs, and the website

**The one idea:** Python works out the clusters and saves them in one small table. The website only shows them.

| Decision | Why |
|---|---|
| **`clusters` table rebuilt in one transaction** | Visitors see the old list or the new one, never half of each. |
| **Pages saved for an hour (`revalidate = 3600`)** | The data changes once a day. A saved page is fast and barely touches the database. |
| **`server-only` in `clusters.ts`** | The build fails if browser code ever imports the database file. |
| **Animation in CSS** | CSS does the moving, so there is no animation library. |
| **`prefers-reduced-motion`** | People who asked for less movement get the finished picture. |
| **Compare before and after when changing the PDF reader** | A price fix turned N350.70 into N35,070. The comparison caught it; the tests hadn't. |

## 9. The redesign (2026-12-26): the skyline and the folder

**The one idea:** the home page is one picture of all the data. Each stripe is one insider, each bar is one week.

| Decision | Why |
|---|---|
| **Empty weeks are kept (`toWeeks`)** | Skipping them would squeeze time and make quiet periods look busy. |
| **The bars are memoised (`memo`)** | Dragging changes the week many times a second. Only the white bar needs to move. |
| **A real `<input type="range">` lies over the chart** | Keyboard, touch and screen readers work without extra code. |
| **The week is saved in the address (`?week=2023-03-13`)** | You can share it, and Back returns to it. It saves 250 ms after you stop, because browsers limit how often an address may change. |
| **The company list lives in `[market]/layout.tsx`** | A layout stays put while the page inside it changes, so the list keeps its place. |
| **Sheets sit in a normal grid and gather with one `transform`** | Each sheet only knows how far it is from the middle. Moving with `transform` doesn't re-lay the page. |

**Read in this order:** `web/src/lib/weeks.ts` → `web/src/components/skyline.tsx` → `web/src/components/reports.tsx` (`toMiddle`) → the Folder part of `globals.css`.

**Mission (motion, 10 minutes):**
1. **Open first:** `web/src/app/globals.css`, at the line `.sheet { animation: spread 600ms var(--ease-settle) 900ms backwards; }`.
2. **Do:** change `900ms` to `calc(900ms + var(--x) * 200ms)`. Save, then reload any company page.
3. **You should see:** on a wide screen with three reports, the right one leaves first (0.7 s), then the middle (0.9 s), then the left (1.1 s).

Which feels better, together or one by one, and why? Keep the one you prefer.

## 10. Staying up to date (2026-12-26): `insider/update.py`

**The one idea:** ask often, work rarely. Checking costs a few small requests. The expensive part runs only when something is new.

| Decision | Why |
|---|---|
| **Look back 4 extra days** | If one download failed yesterday, today's run still finds it. Filings we already have are skipped. |
| **Compare with the last publish, not with "did I fetch anything?"** | If the Mac sleeps after fetching but before publishing, the next run still finishes the job. |
| **`pg_try_advisory_lock`** | A lock in the database, so a second copy leaves at once instead of fighting the first. |
| **Each source has its own `try`** | If the SEC is down, Nigeria still updates. |

**Question to answer aloud:** why would `if new_filings: publish()` be a bug? (Hint: what if the power goes out between the two steps?)

## 11. Reading scans with AI (2026-12-26): `insider/scan.py`

**The one idea:** the AI reads, the code decides. The model is never asked "is this right?"

| Decision | Why |
|---|---|
| **Numbers must be printed in two places** | A misread 7 looks exactly like a real 1. Misreading it the same way twice is much less likely. |
| **Spelling correction is off** | It would turn Nigerian names into English words. |
| **Known-answer test** | We took notices we could already read, spoiled them to look like bad scans, and compared the answers. |
| **Look at real scans too** | The known-answer test missed a misread date ("29th" became "2gth", then "2"). Looking at real pages caught it. |

## 12. The backtest (2026-12-26): `insider/backtest.py`

**The one idea:** decide what counts as winning before you look.

| Decision | Why |
|---|---|
| **Start when the filing is public** | On the trade date, nobody outside could have known. |
| **Compare with companies of the same size** | A stock that rises 5% while similar ones rise 5% told you nothing. |
| **Keep dead companies** | Drop them and every strategy looks better than it was. |
| **Redraw whole months, not single clusters** | Clusters bunch together, so 809 clusters are not 809 separate pieces of evidence. |

**Mission (15 minutes):** in `tests/test_backtest.py`, write `test_a_stock_under_a_dollar_is_left_out`. Copy the shape of the test above
it, give company 999 a price of 0.50 for all 300 days, and check that `used` is False. Run `uv run pytest tests/test_backtest.py`.
Hint: the result also has a `why` column.

## 13. Going online (2026-12-26): `insider/send.py` and `DEPLOY.md`

**The one idea:** the public site gets as little as possible. Two small tables, two countries, and a login that can't change anything.

| Decision | Why |
|---|---|
| **A read-only login for the website** | If the website's password ever leaks, nobody can change or delete the data with it. |
| **An empty list is never sent** | An empty list means something broke at home. The live site should keep the last good one. |
| **Tabs come from the data** | Leave Nigeria out of the online table and its tab, pages and text disappear. No second version of the code. |
| **Tests run on a clean Linux machine at every push** | "It works on my Mac" is not proof. |

**Question to answer aloud:** if someone stole the website's database password, what could they do, and what couldn't they?

## 14. What to check (2026-12-27): `insider/facts.py`, `insider/companies.py`, `web/src/lib/checks.ts`

**The one idea:** a wrong number is worse than no number. Every question on the company page can say nothing.

| Decision | Why |
|---|---|
| **Python finds the numbers, one TypeScript file writes the sentences** | `checks.ts` has no database and no HTML in it, so every sentence can be tested in milliseconds. |
| **"Nobody sold" and "we can't tell" are different** | An empty list means we looked. `NULL` means we have no sales that far back, and the question disappears. |
| **"At least 40% below"** | The price files skip days, so we may miss the true high. The words match what the data can prove. |
| **A crash that might be a share split shows nothing** | A 40-for-1 split looks like a 98% fall. Only a steady share count proves a crash. |
| **Banks show no cash or debts** | Their "debts" are customers' savings. |

**Three bugs only real data showed**
1. Pay reports sent to shareholders reuse the profit label, sometimes in thousands. Filed later, they replaced the right number.
2. One company put part of its sales under one label and the total under another. Sales looked 8 times bigger in a year. Now both years come from one label.
3. A price fell 98% overnight. It was a split.

**How they were found:** compare what we show with the company's own annual report, not with our own code.

**Missions**
1. In `web/src/lib/checks.ts`, delete `runway` and write it again from its tests: `npx vitest run -t runway`.
2. Make the answer change when cash lasts under 12 months. Write the test first.

**Question to answer aloud:** why does "last 12 months" need three numbers (last year + this year so far - the same months last year)?

## 15. More facts and a watchlist (2026-12-29): `insider/news.py`, `insider/value.py`, `web/src/lib/saved.ts`

**The one idea:** more facts is not more proof. Each one helps you ask a better question, and none has been tested as a signal.

| Decision | Why |
|---|---|
| **A habit is the same month, two years running** | Nine directors of Simon Property buy every June. That is a routine, not nine opinions. |
| **Every number has something beside it** | "Up 28%" means little until you know the typical company fell 7%. |
| **Median, not average** | One company priced at 5,000 times its profit would drag the average up for everyone. |
| **Short interest is a link** | FINRA's terms forbid copying it. Reading the terms came before writing the code. |
| **The watchlist lives in the browser** | No accounts, no passwords, no personal data to protect. |
| **The page reads new columns through `to_jsonb`** | If the website goes live before the database has them, it shows fewer answers instead of crashing. |

**Bugs only real data showed**
1. The price files arrive weeks late, so every new cluster had no price change. Now the year ends at the newest price, and the page says which day.
2. One company's only plain share count was four years old. Now a count older than the report is refused.
3. Some businesses are mostly owned by outsiders directly, so price times shares covers only a part. Those show no valuation.
4. Six companies were skipped because a share count had no start date.
5. Emerson appeared to own 100% of itself. The filing was real, but it was about AspenTech. A sweep of every sentence for all 1,414 clusters found it; eight random samples had not.

**Missions**
1. In `web/src/lib/saved.ts`, delete the body of `add` and write it again from its test: `cd web && npx vitest run saved`. Hint: spread, `filter`, `slice`.
2. In `insider/value.py`, delete the body of `typical` and write it again: `uv run pytest tests/test_value.py -k typical`.
3. Change a habit to three years. Write the test first, then see how many habit buyers are left.

**Question to answer aloud:** why must the website ignore an investor whose newest filing says 3%, when an older one says 9.9%?

## 16. Finding your way (2026-12-31): `web/src/app/search/page.tsx`, `glance` in `web/src/lib/checks.ts`

**The one idea:** a feature nobody can find doesn't exist. The new facts were there, but behind a button called "See every purchase".

| Decision | Why |
|---|---|
| **The search is a plain form that changes the address (`/search?q=matador`)** | You can share it, Back works, and it works before the scripts load. |
| **Every word must match, in any order** | "schwab charles" finds Charles Schwab. |
| **`%` and `_` are escaped (`searchWords`)** | In SQL, `%` means "anything". Without this, searching `%` would return every company. |
| **The words are sent beside the SQL, never glued into it** | Someone can type SQL into the box and it stays plain text. This attack is called SQL injection. |
| **`glance` reuses the answers already worked out** | The summary and the full answer can't disagree. |
| **"Clip them together" was deleted** | It was fun to press and told nobody anything. |

**What the check found:** each country list stops at its newest 100, and the US has 1,376. The older ones could not be reached from the list at all. Search fixes that.

**Missions**
1. In `web/src/lib/format.ts`, delete the body of `searchWords` and write it again: `cd web && npx vitest run format`. Hint: `trim`, `slice`, `split`, `filter`, `map`.
2. Search for `100%` on the site, then remove the `.map(...)` from `searchWords` and search for `%`. What changed? Put it back.

**Question to answer aloud:** escaping `%` and stopping SQL injection are two different protections. What does each one stop?
