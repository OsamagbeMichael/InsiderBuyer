import type { Summary } from "./clusters";
import { companyName, daysBetween, MARKETS, money, shortDate } from "./format";

const FIRST_MONDAY = "2023-01-02";

export type WeekCompany = { href: string; name: string; people: number; total: string };
export type Week = { start: string; label: string; people: number; companies: WeekCompany[] };

function addDays(iso: string, days: number) {
  return new Date(Date.parse(iso) + days * 86_400_000).toISOString().slice(0, 10);
}

/** One entry for every week since January 2023, including the empty ones, so the skyline has no missing gaps. */
export function toWeeks(clusters: Summary[]): Week[] {
  const weekOf = (c: Summary) => Math.floor(daysBetween(FIRST_MONDAY, c.start) / 7);
  const count = Math.max(-1, ...clusters.map(weekOf)) + 1;
  const weeks: Week[] = Array.from({ length: count }, (_, i) => {
    const start = addDays(FIRST_MONDAY, i * 7);
    return { start, label: shortDate(start, true), people: 0, companies: [] };
  });
  for (const c of clusters) {
    const week = weeks[weekOf(c)];
    if (!week) continue; // before 2023
    week.people += c.people;
    week.companies.push({
      href: `${MARKETS[c.market].path}/${c.slug}`,
      name: companyName(c.company),
      people: c.people,
      total: money(c.total, c.currency),
    });
  }
  return weeks;
}
