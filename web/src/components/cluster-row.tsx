import Link from "next/link";
import type { Cluster } from "@/lib/clusters";
import { companyName, MARKETS, money, shortDate } from "@/lib/format";

export type Entry = { slug: string; href: string; name: string; people: number; total: string; end: string; samePrice: boolean };

export const toEntry = (c: Cluster): Entry => ({
  slug: c.slug, href: `${MARKETS[c.market].path}/${c.slug}`, name: companyName(c.company),
  people: c.people, total: money(c.total, c.currency), end: shortDate(c.end, true), samePrice: c.samePrice,
});

/** One cluster in a list. Used beside the reports and in the search results. */
export function ClusterRow({ entry: e, current, className = "" }: { entry: Entry; current?: boolean; className?: string }) {
  return (
    <Link
      href={e.href}
      prefetch={false}
      aria-current={current ? "page" : undefined}
      className={`group -mx-3.5 grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-0.5 px-3.5 py-3 hover:bg-petrol/10 aria-[current]:bg-petrol/15 ${className}`}
    >
      <span className="text-lg leading-snug font-semibold underline decoration-petrol/30 underline-offset-4 group-hover:decoration-petrol">{e.name}</span>
      <span className="text-right text-lg leading-snug font-semibold">{e.total}</span>
      <span>{e.people} insiders{e.samePrice && ", all at one price"}</span>
      <span className="text-right">{e.end}</span>
    </Link>
  );
}
