import type { Cluster } from "./clusters";
import { companyName, MARKETS, money, shortDate } from "./format";

export const MOST = 50;

/** One company, with the cluster that was newest when the visitor last looked. */
export type Saved = { key: string; slug: string; href: string; name: string; people: number; total: string; end: string };

export function toSaved(c: Cluster): Saved {
  return {
    key: c.key, slug: c.slug, href: `${MARKETS[c.market].path}/${c.slug}`, name: companyName(c.company),
    people: c.people, total: money(c.total, c.currency), end: shortDate(c.end, true),
  };
}

/** Anything unreadable counts as an empty list, so a damaged entry can never break the page. */
export function parse(text: string | null): Saved[] {
  try {
    const found: unknown = JSON.parse(text ?? "[]");
    return Array.isArray(found) ? found.filter((e): e is Saved => typeof e?.key === "string" && typeof e.slug === "string" && /^\/[a-z]/.test(e.href)) : [];
  } catch {
    return [];
  }
}

/** Newest first. Saving a company again replaces its old entry. */
export const add = (list: Saved[], entry: Saved) => [entry, ...list.filter((e) => e.key !== entry.key)].slice(0, MOST);
export const remove = (list: Saved[], key: string) => list.filter((e) => e.key !== key);

/** Swap in newly found clusters without changing the order. */
export const replace = (list: Saved[], entry: Saved) => list.map((e) => (e.key === entry.key ? entry : e));
