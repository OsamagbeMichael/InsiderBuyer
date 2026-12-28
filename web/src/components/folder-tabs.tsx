import Link from "next/link";
import { markets } from "@/lib/clusters";
import { MARKETS, type Market } from "@/lib/format";

/** The countries as folder tabs. Sits directly on top of a .folder. */
export async function FolderTabs({ current }: { current?: Market }) {
  return (
    <nav aria-label="Country" className="flex pl-2 sm:pl-6">
      {(await markets()).map((key) => (
        <Link
          key={key}
          href={MARKETS[key].path}
          aria-current={key === current ? "page" : undefined}
          className="tab -mr-1.5 flex min-h-13 items-center bg-manila-shade px-5 font-semibold whitespace-nowrap text-petrol hover:bg-manila aria-[current]:bg-manila sm:px-10 sm:text-lg"
        >
          {MARKETS[key].name}
        </Link>
      ))}
    </nav>
  );
}
