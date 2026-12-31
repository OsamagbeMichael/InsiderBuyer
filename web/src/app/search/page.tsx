import { ClusterRow, toEntry } from "@/components/cluster-row";
import { FOUND, search } from "@/lib/clusters";

export const metadata = { title: "Search" };

/** /search?q=matador. The words live in the address, so a search can be shared and Back returns to it. */
export default async function Page({ searchParams }: PageProps<"/search">) {
  const { q } = await searchParams;
  const text = (Array.isArray(q) ? q[0] : q ?? "").trim().slice(0, 80);
  const found = await search(text);

  return (
    <div className="folder min-h-96 p-5 sm:p-8 lg:p-12">
      <div className="max-w-3xl">
        <h1 className="text-4xl leading-[1.02] font-extrabold tracking-[-0.03em] text-balance break-words sm:text-5xl">{text ? `Results for “${text}”` : "Search"}</h1>
        {!text && <p className="mt-4 text-lg">Type a company name or ticker in the box at the top.</p>}
        {text && !found.length && (
          <p className="mt-4 text-lg">No match. A company is only here if three or more insiders bought its shares within a week since January 2023.</p>
        )}
        {found.length === FOUND && <p className="mt-4">Showing the newest {FOUND}. Add another word to narrow it down.</p>}
        <ul className="mt-6">{found.map((c) => <li key={c.slug}><ClusterRow entry={toEntry(c)} /></li>)}</ul>
      </div>
    </div>
  );
}
