-- One row per Form 4 filing we have read. Lets ingest skip filings it already has.
CREATE TABLE IF NOT EXISTS filings (
    accession   text PRIMARY KEY,          -- e.g. 0001127602-26-031234, unique per filing
    issuer_cik  text NOT NULL,
    filed_on    date NOT NULL,
    url         text NOT NULL
);

-- One row per transaction line inside a Form 4 (one filing can hold several).
CREATE TABLE IF NOT EXISTS trades (
    accession     text    NOT NULL REFERENCES filings(accession) ON DELETE CASCADE,
    line_no       int     NOT NULL,        -- position in the filing, so re-ingesting never duplicates
    issuer_cik    text    NOT NULL,
    ticker        text,
    company       text    NOT NULL,
    insider_cik   text    NOT NULL,
    insider_name  text    NOT NULL,
    title         text,                    -- "CEO", "Director", ...
    is_officer    boolean NOT NULL DEFAULT false,
    is_director   boolean NOT NULL DEFAULT false,
    trade_date    date    NOT NULL,
    code          text    NOT NULL,        -- P = open-market buy, S = sale, A = grant, M = option exercise...
    shares        numeric NOT NULL,
    price         numeric,
    shares_after  numeric,
    filed_on      date    NOT NULL,
    PRIMARY KEY (accession, line_no)
);
CREATE INDEX IF NOT EXISTS trades_buys_idx ON trades (issuer_cik, trade_date) WHERE code = 'P';

-- One row per cluster found. The unique key stops the same cluster alerting twice.
CREATE TABLE IF NOT EXISTS alerts (
    issuer_cik    text    NOT NULL,
    ticker        text,
    company       text    NOT NULL,
    window_start  date    NOT NULL,
    window_end    date    NOT NULL,
    n_insiders    int     NOT NULL,
    insiders      text    NOT NULL,        -- "Jane Doe (CEO), John Roe (Director)"
    total_value   numeric NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    notified      boolean NOT NULL DEFAULT false,
    PRIMARY KEY (issuer_cik, window_start)
);

-- ── Multi-market (added 2026-12-22) ─────────────────────────────────────────────
-- ADD COLUMN IF NOT EXISTS makes this file safe to run again on a database that already has data.
-- For Nigeria, issuer_cik holds 'NG:SYMBOL' and insider_cik holds a normalised name,
-- because NGX forms carry no person ID.
ALTER TABLE filings ADD COLUMN IF NOT EXISTS market text NOT NULL DEFAULT 'US';   -- US or NG: where it was filed
ALTER TABLE filings ADD COLUMN IF NOT EXISTS status text NOT NULL DEFAULT 'ok';   -- ok, review or duplicate
ALTER TABLE filings ADD COLUMN IF NOT EXISTS note   text;                         -- why it needs review
ALTER TABLE trades  ADD COLUMN IF NOT EXISTS market text NOT NULL DEFAULT 'US';
ALTER TABLE trades  ADD COLUMN IF NOT EXISTS currency text NOT NULL DEFAULT 'USD';
ALTER TABLE trades  ADD COLUMN IF NOT EXISTS planned boolean;                     -- 10b5-1 box ticked; NULL = not stated
ALTER TABLE alerts  ADD COLUMN IF NOT EXISTS currency text NOT NULL DEFAULT 'USD';

-- Where each SEC filer is based. This is how we find Canadian companies inside US data.
CREATE TABLE IF NOT EXISTS issuers (
    issuer_cik  text PRIMARY KEY,
    name        text NOT NULL,
    country     text                      -- 'CA', 'US', or the SEC's own code for anywhere else
);

-- One row each time the website's list is rebuilt. If trades has grown since, there is something new to publish.
CREATE TABLE IF NOT EXISTS published (
    at      timestamptz PRIMARY KEY DEFAULT now(),
    trades  bigint NOT NULL
);
ALTER TABLE published ADD COLUMN IF NOT EXISTS sent timestamptz;   -- when this list reached the online database
