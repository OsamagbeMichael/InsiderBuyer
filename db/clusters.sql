-- ── Public website (added 2026-12-24) ───────────────────────────────────────────
-- Finished clusters only, rebuilt by `python -m insider.publish`. The website reads this one small
-- table and nothing else, so it can be hosted cheaply and never exposes the raw data.
CREATE TABLE IF NOT EXISTS clusters (
    slug          text PRIMARY KEY,        -- used in the page address: xrn-2026-12-02
    market        text    NOT NULL,        -- US, CA or NG. Each cluster belongs to exactly one
    ticker        text,
    company       text    NOT NULL,
    window_start  date    NOT NULL,
    window_end    date    NOT NULL,
    n_insiders    int     NOT NULL,
    total_value   numeric NOT NULL,
    currency      text    NOT NULL,
    same_price    boolean NOT NULL,
    buys          jsonb   NOT NULL         -- [{name, title, date, shares, price, value, url}]
);
CREATE INDEX IF NOT EXISTS clusters_latest_idx ON clusters (market, window_end DESC);

-- ── Facts to check (added 2026-12-27) ───────────────────────────────────────────
ALTER TABLE clusters ADD COLUMN IF NOT EXISTS issuer_cik text;    -- finds the company below. NULL for Nigeria
ALTER TABLE clusters ADD COLUMN IF NOT EXISTS sales jsonb;        -- who sold within 30 days. NULL = we can't tell
ALTER TABLE clusters ADD COLUMN IF NOT EXISTS fall jsonb;         -- {high, on, paid, below}. NULL = not enough prices

-- ── More signals (added 2026-12-29) ─────────────────────────────────────────────
ALTER TABLE clusters ADD COLUMN IF NOT EXISTS habit jsonb;        -- {habit, first, again}: how many buyers of each kind. NULL = too little history
ALTER TABLE clusters ADD COLUMN IF NOT EXISTS run_up jsonb;       -- {change, usual, to}: the price over the year to that day. NULL = not enough prices

-- One row per company in the list above, from its own SEC reports. Filled by `python -m insider.companies`.
CREATE TABLE IF NOT EXISTS companies (
    issuer_cik  text PRIMARY KEY,
    figures     jsonb,                     -- sales, profit, cash, what it owes, cash used. NULL = none we can read
    report      jsonb,                     -- latest annual report: {form, filed, url, risks}
    checked_at  timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE companies ADD COLUMN IF NOT EXISTS news jsonb;        -- {since, items: [{kind, date, url}]}. NULL = files no announcements
ALTER TABLE companies ADD COLUMN IF NOT EXISTS owners jsonb;      -- [{filer, name, percent, filed, url}] from Schedules 13D and 13G
ALTER TABLE companies ADD COLUMN IF NOT EXISTS value jsonb;       -- price against profit, sales and book value, from `python -m insider.value`
