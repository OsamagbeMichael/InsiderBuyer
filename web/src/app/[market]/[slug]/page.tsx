import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";
import { Checks } from "@/components/checks";
import { Company } from "@/components/company";
import { checks, glance } from "@/lib/checks";
import { bySlug } from "@/lib/clusters";
import { companyName, marketFromPath, MARKETS, money, monthName, personName, shortDate } from "@/lib/format";

export const revalidate = 3600;
export const generateStaticParams = () => []; // build each page on its first visit, then keep it

const getCluster = cache(bySlug); // the title and the page share one query
type Props = PageProps<"/[market]/[slug]">;

async function load(params: Props["params"]) {
  const { market, slug } = await params;
  const cluster = await getCluster(slug);
  return cluster && cluster.market === marketFromPath(market) ? cluster : undefined;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const c = await load(params);
  return c ? { title: companyName(c.company), description: `${c.people} insiders bought ${money(c.total, c.currency)} of shares.` } : {};
}

export default async function Page({ params }: Props) {
  const c = await load(params);
  if (!c) notFound();

  return (
    <>
      <Link href={MARKETS[c.market].path} className="mb-3 inline-flex min-h-11 items-center underline underline-offset-4 lg:hidden">
        All {MARKETS[c.market].name} companies
      </Link>
      <Company cluster={c} heading="h1" glance={glance(c)} />

      <h2 className="mt-10 text-2xl font-bold">What to check</h2>
      <Checks groups={checks(c)} />

      <h2 className="mt-10 text-2xl font-bold">Purchases</h2>
      <div className="mt-4 overflow-x-auto bg-paper px-5 py-2" tabIndex={0} role="region" aria-label="Purchases">
        <table className="w-full min-w-xl text-left">
          <thead className="text-sm">
            <tr className="*:py-2 *:font-normal">
              <th>Insider</th><th>Date</th><th className="text-right">Shares</th><th className="text-right">Price</th>
              <th className="text-right">Total</th><th className="text-right">Source</th>
            </tr>
          </thead>
          <tbody>
            {c.buys.map((b, i) => (
              <tr key={i} className="border-t border-petrol/15 *:py-3">
                <td className="pr-4 font-semibold">{personName(b.name, c.market)}{b.habit && c.buys.findIndex((other) => other.person === b.person) === i && <span className="block text-sm font-normal">Buys every {monthName(b.date)}</span>}</td>
                <td className="pr-4 whitespace-nowrap">{shortDate(b.date)}</td>
                <td className="pl-4 text-right">{Math.round(b.shares).toLocaleString("en")}</td>
                <td className="pl-4 text-right">{money(b.price, c.currency, false)}</td>
                <td className="pl-4 text-right">{money(b.value, c.currency)}</td>
                <td className="pl-4 text-right"><a href={b.url} target="_blank" rel="noreferrer" className="inline-block py-1 underline underline-offset-4">Filing</a></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
