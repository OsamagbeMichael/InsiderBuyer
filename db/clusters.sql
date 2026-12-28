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
