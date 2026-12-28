// Everything the site reads from the database. "server-only" makes the build fail if a
// browser component ever imports this file, so the database address can't leak.
import "server-only";
import postgres from "postgres";
import { cache } from "react";
import type { Checkable } from "./checks";
import { MARKETS, type Buy, type Market } from "./format";

export type Cluster = {
  slug: string;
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

const columns = sql`slug, market, ticker, company, window_start::text AS start, window_end::text AS "end",
  n_insiders AS people, total_value::float8 AS total, currency, same_price AS "samePrice", buys`;

/** The countries in this database, in tab order. Online, Nigeria is missing until the exchange agrees. */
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

/** One cluster with everything its own page needs: who sold, the price fall, and the company's reports. */
export async function bySlug(slug: string): Promise<(Cluster & Checkable) | undefined> {
  const [cluster] = await sql<(Cluster & Checkable)[]>`SELECT ${columns}, sales, fall, figures, report
    FROM clusters LEFT JOIN companies USING (issuer_cik) WHERE slug = ${slug}`;
  return cluster;
}
