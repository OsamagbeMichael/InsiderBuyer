import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Company } from "@/components/company";
import { latest, markets } from "@/lib/clusters";
import { marketFromPath, MARKETS } from "@/lib/format";

export const revalidate = 3600;
export const generateStaticParams = async () => (await markets()).map((key) => ({ market: MARKETS[key].path.slice(1) }));

export async function generateMetadata({ params }: PageProps<"/[market]">): Promise<Metadata> {
  const market = marketFromPath((await params).market);
  return market ? { title: MARKETS[market].name } : {};
}

/** The newest company's reports, beside the list. Phones show only the list. */
export default async function Page({ params }: PageProps<"/[market]">) {
  const market = marketFromPath((await params).market);
  if (!market) notFound();
  const [newest] = await latest(market, 1);
  if (!newest) notFound();

  return (
    <div className="max-lg:hidden">
      <Company cluster={newest} heading="h2" />
      <Link href={`${MARKETS[market].path}/${newest.slug}`} className="mt-5 inline-flex min-h-12 items-center bg-petrol px-5 font-semibold text-chalk hover:bg-petrol/85">Check this company</Link>
    </div>
  );
}
