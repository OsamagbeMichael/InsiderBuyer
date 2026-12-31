"use client";

import { useSelectedLayoutSegment } from "next/navigation";
import { useState } from "react";
import { ClusterRow, type Entry } from "./cluster-row";

const STEP = 12;
export const LISTED = 100; // the layout sends at most this many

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
            <ClusterRow entry={e} current={open === e.slug} className={!open && i === 0 ? "lg:bg-petrol/15" : ""} />
          </li>
        ))}
      </ul>
      {shown < entries.length ? (
        <button type="button" onClick={() => setShown(shown + STEP)} className="mt-3 min-h-11 cursor-pointer underline underline-offset-4 hover:no-underline">Show more companies</button>
      ) : entries.length >= LISTED && (
        <p className="mt-3">These are the newest {LISTED}. Search by name to find older ones.</p>
      )}
    </div>
  );
}
