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

## 4. Your piece: `cluster_windows`

In `insider/clusters.py`. The docstring is the full spec. It's about 15 lines of plain Python: a `while` loop, a set, and date maths with `timedelta`.

```bash
uv run pytest tests/test_clusters.py      # 6 tests; they fail until you write it
```

When all 6 pass, refresh the dashboard: the warning disappears and the Clusters table fills in. Then run `uv run --env-file .env python -m insider.detect` for your first real alerts.

If you get stuck, ask for **one hint**. Hint 1 is already in the docstring.

**Predict before you write:** for `[(Jan 1, A), (Jan 3, B), (Jan 9, C), (Jan 10, D)]` with `window_days=7, min_insiders=3`, what does it return? Write your answer down, then add it as a seventh test.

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
