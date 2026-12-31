// Everything the site reads from the database. "server-only" makes the build fail if a
// browser component ever imports this file, so the database address can't leak.
import "server-only";
import postgres from "postgres";
import { cache } from "react";
import type { Checkable } from "./checks";
import { MARKETS, searchWords, type Buy, type Market } from "./format";

export type Cluster = {
  slug: string;
  key: string; // the company, the same in every one of its clusters
  market: Market;
  ticker: string | null;
  company: string;
  start: string;
  end: string;
  people: number;
  total: number;
  currency: string;
  samePrice: boolean;
  buys: Buy[];
};

const store = globalThis as unknown as { sql?: ReturnType<typeof postgres> };
// prepare: false because hosted databases share connections between visitors
// reuse the connection across hot reloads in dev, or Postgres runs out of slots
const sql = (store.sql ??= postgres(process.env.DATABASE_URL!, { max: 5, idle_timeout: 20, prepare: false }));

const columns = sql`slug, coalesce(issuer_cik, company) AS key, market, ticker, company, window_start::text AS start, window_end::text AS "end",
  n_insiders AS people, total_value::float8 AS total, currency, same_price AS "samePrice", buys`;

/** The countries in this database, in tab order. */
export const markets = cache(async (): Promise<Market[]> => {
  const found = new Set((await sql<{ market: Market }[]>`SELECT DISTINCT market FROM clusters`).map((row) => row.market));
  return (Object.keys(MARKETS) as Market[]).filter((key) => found.has(key));
});

export function latest(market: Market, limit = 100): Promise<Cluster[]> {
  return sql<Cluster[]>`SELECT ${columns} FROM clusters WHERE market = ${market}
    ORDER BY window_end DESC, total_value DESC LIMIT ${limit}`;
}

export type Summary = Pick<Cluster, "slug" | "market" | "company" | "start" | "people" | "total" | "currency">;

/** Every cluster without its purchases, biggest first. The skyline is built from this. */
export function everyCluster(): Promise<Summary[]> {
  return sql<Summary[]>`SELECT slug, market, company, window_start::text AS start, n_insiders AS people,
    total_value::float8 AS total, currency FROM clusters ORDER BY n_insiders DESC, total_value DESC`;
}

/** One cluster with everything its own page needs: who sold, the price before, and the company's reports.
 *  The newer columns are read through to_jsonb, which gives null instead of an error if the online database doesn't have them yet. */
export async function bySlug(slug: string): Promise<(Cluster & Checkable) | undefined> {
  const [cluster] = await sql<(Cluster & Checkable)[]>`SELECT ${columns}, sales, fall, figures, report,
      to_jsonb(k)->'run_up' AS "runUp", to_jsonb(k)->'habit' AS habit,
      to_jsonb(c)->'news' AS news, to_jsonb(c)->'owners' AS owners, to_jsonb(c)->'value' AS value
    FROM clusters k LEFT JOIN companies c USING (issuer_cik) WHERE slug = ${slug}`;
  return cluster;
}

export const FOUND = 50;

/** Every cluster of the companies whose name or ticker holds all of these words, in every country. An exact ticker comes first. */
export function search(text: string): Promise<Cluster[]> {
  const words = searchWords(text);
  if (!words.length) return Promise.resolve([]);
  return sql<Cluster[]>`SELECT ${columns} FROM clusters
    WHERE company || ' ' || coalesce(ticker, '') ILIKE ALL(${words.map((word) => `%${word}%`)})
    ORDER BY upper(coalesce(ticker, '')) = ${text.trim().toUpperCase()} DESC, window_end DESC, total_value DESC LIMIT ${FOUND}`;
}

/** The newest cluster of each of these companies, for the watchlist. */
export function newestOf(keys: string[]): Promise<Cluster[]> {
  return sql<Cluster[]>`SELECT DISTINCT ON (coalesce(issuer_cik, company)) ${columns} FROM clusters
    WHERE coalesce(issuer_cik, company) = ANY(${keys}) ORDER BY coalesce(issuer_cik, company), window_end DESC`;
}
