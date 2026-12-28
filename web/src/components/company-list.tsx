"use client";

import Link from "next/link";
import { useSelectedLayoutSegment } from "next/navigation";
import { useState } from "react";

const STEP = 12;

export type Entry = { slug: string; href: string; name: string; people: number; total: string; end: string; samePrice: boolean };

/** Lives in the layout, so it keeps its place while the reports beside it change.
 *  With no company in the address, the first one is on show. On phones an open company replaces the list. */
export function CompanyList({ entries, note }: { entries: Entry[]; note?: string }) {
  const open = useSelectedLayoutSegment();
  const [shown, setShown] = useState(STEP);
  const Heading = open ? "p" : "h1";

  return (
    <div className={open ? "max-lg:hidden" : undefined}>
      <Heading className="text-4xl leading-[1.02] font-extrabold tracking-[-0.03em] text-balance sm:text-5xl">Insiders who bought in the same week</Heading>
      {note && <p className="mt-4">{note}</p>}
      <ul className="mt-6">
        {entries.slice(0, shown).map((e, i) => (
          <li key={e.slug}>
            <Link
              href={e.href}
              aria-current={open === e.slug ? "page" : undefined}
              className={`group -mx-3.5 grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-0.5 px-3.5 py-3 hover:bg-petrol/10 aria-[current]:bg-petrol/15 ${!open && i === 0 ? "lg:bg-petrol/15" : ""}`}
            >
              <span className="text-lg leading-snug font-semibold underline decoration-petrol/30 underline-offset-4 group-hover:decoration-petrol">{e.name}</span>
              <span className="text-right text-lg leading-snug font-semibold">{e.total}</span>
              <span>{e.people} insiders{e.samePrice && ", all at one price"}</span>
              <span className="text-right">{e.end}</span>
            </Link>
          </li>
        ))}
      </ul>
      {shown < entries.length && (
        <button type="button" onClick={() => setShown(shown + STEP)} className="mt-3 min-h-11 cursor-pointer underline underline-offset-4 hover:no-underline">Show more companies</button>
      )}
    </div>
  );
}
