import { notFound } from "next/navigation";
import { CompanyList } from "@/components/company-list";
import { FolderTabs } from "@/components/folder-tabs";
import { latest, markets } from "@/lib/clusters";
import { companyName, marketFromPath, MARKETS, money, shortDate, type Market } from "@/lib/format";

const NOTE: Partial<Record<Market, string>> = {
  CA: "Only Canadian companies that also report to the US SEC are included.",
  NG: "Notices that can’t be read with confidence are left out.",
};

/** The folder. Tabs and list stay put while the page inside changes. */
export default async function MarketLayout({ children, params }: LayoutProps<"/[market]">) {
  const market = marketFromPath((await params).market);
  if (!market || !(await markets()).includes(market)) notFound();

  const entries = (await latest(market)).map((c) => ({
    slug: c.slug,
    href: `${MARKETS[market].path}/${c.slug}`,
    name: companyName(c.company),
    people: c.people,
    total: money(c.total, c.currency),
    end: shortDate(c.end, true),
    samePrice: c.samePrice,
  }));

  return (
    <>
      <FolderTabs current={market} />
      <div className="folder grid gap-x-14 p-5 sm:p-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,8fr)] lg:p-12">
        <CompanyList key={market} entries={entries} note={NOTE[market]} />
        <div className="min-w-0">{children}</div>
      </div>
    </>
  );
}
