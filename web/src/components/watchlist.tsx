"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { parse, remove, replace, type Saved } from "@/lib/saved";
import { change, useSavedText } from "@/lib/watchlist";

/** Shows what was saved straight away, then checks whether any of those companies has a newer cluster. */
export function Watchlist() {
  const text = useSavedText();
  const list = parse(text ?? null);
  const [newest, setNewest] = useState<Record<string, Saved>>({});
  const query = new URLSearchParams(list.map((e) => ["company", e.key]).sort()).toString();

  useEffect(() => {
    if (!query) return;
    const stop = new AbortController();
    fetch(`/api/newest?${query}`, { signal: stop.signal })
      .then((r) => (r.ok ? r.json() : []))
      .then((found: Saved[]) => setNewest(Object.fromEntries(found.map((e) => [e.key, e]))))
      .catch(() => {}); // offline: the saved copy is still on screen
    return () => stop.abort();
  }, [query]);

  if (text === undefined) return null;
  if (!list.length) {
    return (
      <>
        <p className="mt-4 text-lg">You haven’t added a company yet.</p>
        <Link href="/united-states" className="mt-6 inline-flex min-h-12 items-center bg-petrol px-5 font-semibold text-chalk hover:bg-petrol/85">Browse companies</Link>
      </>
    );
  }
  return (
    <>
      <p className="mt-4">Saved in this browser only.</p>
      <ul className="mt-6">
        {list.map((saved) => {
          const e = newest[saved.key] ?? saved;
          return (
            <li key={saved.key} className="flex flex-col items-start sm:flex-row sm:items-center sm:gap-4">
              <Link
                href={e.href}
                onClick={() => change((all) => replace(all, e))}
                className="group -mx-3.5 grid min-w-0 self-stretch sm:flex-1 grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-0.5 px-3.5 py-3 hover:bg-petrol/10"
              >
                <span className="text-lg leading-snug font-semibold underline decoration-petrol/30 underline-offset-4 group-hover:decoration-petrol">{e.name}</span>
                <span className="text-right text-lg leading-snug font-semibold">{e.total}</span>
                <span>{e.people} insiders{e.slug !== saved.slug && <strong className="block">New since you last looked</strong>}</span>
                <span className="text-right">{e.end}</span>
              </Link>
              <button type="button" aria-label={`Remove ${e.name}`} onClick={() => change((all) => remove(all, saved.key))} className="min-h-11 cursor-pointer underline underline-offset-4 hover:no-underline">Remove</button>
            </li>
          );
        })}
      </ul>
    </>
  );
}
