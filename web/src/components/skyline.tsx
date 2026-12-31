"use client";

import Link from "next/link";
import { memo, useEffect, useState, useSyncExternalStore } from "react";
import type { Week } from "@/lib/weeks";

const FEW = 6;
const NOTES: Record<string, string> = {
  "2023-03-06": "Silicon Valley Bank collapsed on March 10.",
  "2023-03-13": "Silicon Valley Bank had collapsed on March 10. Many of the companies here are banks.",
};

/** Memoised: dragging changes the chosen week many times a second, and these never need to change with it. */
const Bars = memo(function Bars({ weeks, peak }: { weeks: Week[]; peak: number }) {
  return weeks.map((week, i) => (
    <div key={week.start} className="bar rise min-w-0 flex-1" style={{ height: `${(week.people / peak) * 100}%`, animationDelay: `${i * 5}ms` }} />
  ));
});

const never = () => () => {};

/** The week in the address bar, if any. The server doesn't know it, so it renders the default first. */
function useWeekInAddress() {
  return useSyncExternalStore(never, () => new URLSearchParams(window.location.search).get("week"), () => null);
}

export function Skyline({ weeks }: { weeks: Week[] }) {
  const linked = useWeekInAddress();
  const [picked, setPicked] = useState<string | null>(null);
  const [expanded, setExpanded] = useState(false);

  const find = (start: string | null) => weeks.findIndex((w) => w.start === start);
  const chosen = [find(picked ?? linked), weeks.length - 1].find((i) => i >= 0);

  // Save the week in the address once the drag settles, so it can be shared and Back returns to it.
  useEffect(() => {
    if (!picked) return;
    const timer = setTimeout(() => window.history.replaceState(null, "", `?week=${picked}`), 250);
    return () => clearTimeout(timer);
  }, [picked]);

  if (chosen === undefined) return <h1 className="py-16 text-4xl font-extrabold">No clusters yet</h1>;

  const week = weeks[chosen];
  const peak = Math.max(...weeks.map((w) => w.people));
  const busiest = weeks.findIndex((w) => w.people === peak);
  const show = (i: number) => {
    setPicked(weeks[i].start);
    setExpanded(false);
  };
  const { companies } = week;
  const newest = chosen === weeks.length - 1;
  const years = weeks.flatMap((w, i) => (i === 0 || w.start.slice(0, 4) !== weeks[i - 1].start.slice(0, 4) ? [{ year: w.start.slice(0, 4), i }] : []));

  return (
    <>
      <section className="relative pt-2">
        <div className="pointer-events-none mb-8 min-[860px]:absolute min-[860px]:top-2 min-[860px]:left-[23%] min-[860px]:mb-0 min-[860px]:w-[62%]">
          <h1 className="text-[clamp(2.6rem,5.2vw,5rem)] leading-[0.98] font-extrabold tracking-[-0.03em] text-balance">
            Every time a company’s insiders bought together
          </h1>
        </div>
        <div className="chart relative flex items-end min-[860px]:gap-px" style={{ "--peak": peak } as React.CSSProperties}>
          <Bars weeks={weeks} peak={peak} />
          <div aria-hidden className="pointer-events-none absolute inset-y-0 min-w-[3px] bg-petrol" style={{ left: `${(chosen / weeks.length) * 100}%`, width: `${100 / weeks.length}%` }}>
            <div className="absolute inset-y-0 left-1/2 w-px bg-haze/50" />
            <div className="bar chosen absolute inset-x-0 bottom-0" style={{ height: `${(week.people / peak) * 100}%` }} />
          </div>
          <input
            type="range" min={0} max={weeks.length - 1} value={chosen}
            onChange={(e) => show(Number(e.target.value))}
            aria-label="Choose a week" aria-valuetext={`Week of ${week.label}, ${week.people} insiders`}
            className="scrub absolute inset-0 m-0 size-full"
          />
        </div>
        <div className="relative h-9 border-t border-haze/60 text-haze" aria-hidden>
          {years.map(({ year, i }) => <span key={year} className="absolute top-2" style={{ left: `${(i / weeks.length) * 100}%` }}>{year}</span>)}
        </div>
        <p className="mt-2 text-lg text-haze">Each bar is one week. Taller means more directors and executives buying.</p>
      </section>

      <section className="mt-10 grid items-start gap-x-16 gap-y-8 lg:grid-cols-[5fr_7fr]">
        <div>
          <h2 className="text-3xl font-extrabold tracking-tight sm:text-[2.75rem] sm:leading-[1.05]">Week of {week.label}</h2>
          <p className="mt-4 text-xl">
            {companies.length
              ? `${week.people} insiders bought at ${companies.length} ${companies.length === 1 ? "company" : "companies"}.`
              : "No clusters started this week."}
          </p>
          {NOTES[week.start] && <p className="mt-2 text-lg text-haze">{NOTES[week.start]}</p>}
          <div className="mt-7 flex flex-wrap items-center gap-x-6 gap-y-3">
            <Link href="/united-states" className="inline-flex min-h-12 items-center bg-orange px-5 font-semibold text-petrol hover:bg-chalk">Browse companies</Link>
            <button type="button" onClick={() => show(newest ? busiest : weeks.length - 1)} className="min-h-12 cursor-pointer underline underline-offset-4 hover:text-haze">
              {newest ? "Show the busiest week" : "Show the latest week"}
            </button>
          </div>
        </div>
        <div className="lg:min-h-[23rem]">
          <ul>
            {companies.slice(0, expanded ? undefined : FEW).map((c) => (
              <li key={c.href}>
                <Link href={c.href} prefetch={false} className="group -mx-3 grid grid-cols-[minmax(0,1fr)_auto] gap-x-6 px-3 py-3 text-lg hover:bg-chalk/10 sm:grid-cols-[minmax(0,1fr)_7rem_6rem] sm:text-xl">
                  <span className="font-semibold underline decoration-haze/50 underline-offset-4 group-hover:decoration-chalk">{c.name}</span>
                  <span className="text-haze max-sm:row-start-2">{c.people} insiders</span>
                  <span className="text-right">{c.total}</span>
                </Link>
              </li>
            ))}
          </ul>
          {companies.length > FEW && !expanded && (
            <button type="button" onClick={() => setExpanded(true)} className="mt-3 min-h-11 cursor-pointer underline underline-offset-4 hover:text-haze">Show all {companies.length} companies</button>
          )}
        </div>
      </section>
    </>
  );
}
