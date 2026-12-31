export type Buy = {
  person: string;
  name: string;
  title: string | null;
  role: "ceo" | "cfo" | "both" | "executive" | "director";
  date: string; // 2026-12-02
  shares: number;
  price: number;
  value: number;
  url: string;
  habit?: true; // also bought in this month in each of the two years before
};

export const MARKETS = {
  US: { path: "/united-states", name: "United States" },
  CA: { path: "/canada", name: "Canada" },
  NG: { path: "/nigeria", name: "Nigeria" },
} as const;
export type Market = keyof typeof MARKETS;

/** "nigeria" in the address bar -> "NG" in the database. */
export function marketFromPath(segment: string): Market | undefined {
  return (Object.keys(MARKETS) as Market[]).find((key) => MARKETS[key].path === `/${segment}`);
}

/** "Charles  schwab" -> ["Charles", "schwab"], ready for a LIKE search, where % and _ would otherwise match anything. */
export function searchWords(text: string): string[] {
  return text.trim().slice(0, 80).split(/\s+/).filter(Boolean).map((word) => word.replace(/[\\%_]/g, "\\$&"));
}

const DAY = 86_400_000;

/** Whole days between two dates written as 2026-12-02. */
export function daysBetween(from: string, to: string): number {
  return Math.round((Date.parse(to) - Date.parse(from)) / DAY);
}

export function money(value: number, currency: string, compact = true): string {
  return new Intl.NumberFormat("en", {
    style: "currency",
    currency,
    currencyDisplay: "narrowSymbol",
    ...(compact ? { notation: "compact", maximumFractionDigits: 1 } : { maximumFractionDigits: 2 }),
  }).format(value);
}

export function shortDate(iso: string, year = false): string {
  return new Intl.DateTimeFormat("en", {
    day: "numeric",
    month: "short",
    ...(year && { year: "numeric" }),
    timeZone: "UTC", // the date has no time, so never let a timezone move it by a day
  }).format(new Date(iso));
}

/** 2026-12-02 -> December */
export function monthName(iso: string): string {
  return new Intl.DateTimeFormat("en", { month: "long", timeZone: "UTC" }).format(new Date(iso));
}

const KEEP_CAPS = new Set("AG BCB BDC CAO CEO CFO COO CTO CVB EVP GM HR II III IV LLC LP MTN NV RB RLJ SVP UBA UMH US VFD VP".split(" "));

/** Filings mix "JANE DOE" and "Jane Doe". Only shouting is changed; "McDonald" stays as filed. */
export function calm(text: string): string {
  if (text !== text.toUpperCase()) return text;
  return text
    .toLowerCase()
    .replace(/(^|[\s\-./(&'])([a-z])/g, (_, before, letter) => before + letter.toUpperCase())
    .replace(/[A-Za-z]+/g, (word) => (KEEP_CAPS.has(word.toUpperCase()) ? word.toUpperCase() : word));
}

/** The SEC adds a state to some names ("KINETA, INC./DE") and files Charles Schwab surname first. */
export function companyName(filed: string): string {
  const name = filed.replace(/\s*\/\s*[A-Z]{2,3}\s*\/?$/, "").replace("SCHWAB CHARLES", "CHARLES SCHWAB");
  return calm(name.trim());
}

const FIRM = /\b(l\.?l\.?c|l\.?p|inc|corp|ltd|fund|trust|partners|capital|holdings?|group|management|mgmt|investments?|advisors|ventures|spv|scsp|foundation|company)\b|&|\d/i;
const PARTICLE = /^(van|von|de|del|della|der|den|di|da|du|dos|st\.?)$/i;
const SUFFIX = /^(jr|sr|ii|iii|iv|md|m\.d|phd|ph\.d)\.?,?$/i;

/** The SEC writes people as "DOE JANE A JR". Readers expect "Jane A Doe Jr". Firms are left alone. */
export function personName(filed: string, market: Market): string {
  const words = filed.trim().replace(/^(mr|mrs|ms|miss)\b\.?\s*/i, "").split(/\s+/);
  if (market === "NG" || words.length < 2 || FIRM.test(filed)) return calm(words.join(" "));
  const suffix = words.filter((w) => SUFFIX.test(w));
  const rest = words.filter((w) => !SUFFIX.test(w));
  let surname = 1; // how many words the surname takes: "VAN HORN" is two, "DE LA VEGA" is three
  while (surname < rest.length - 1 && (PARTICLE.test(rest[surname - 1]) || (surname === 2 && /^la$/i.test(rest[1])))) surname++;
  const ordered = [...rest.slice(surname), ...rest.slice(0, surname)].map((w) => w.replace(/,$/, ""));
  return calm([...ordered, ...suffix].join(" "));
}

export type Person = { person: string; name: string; title: string | null; role: Buy["role"]; date: string; shares: number; value: number };

/** One entry per person, on the day they first bought, earliest first. */
export function people(buys: Buy[], market: Market): Person[] {
  const found = new Map<string, Person>();
  for (const buy of buys) {
    const known = found.get(buy.person);
    if (known) {
      known.shares += buy.shares;
      known.value += buy.value;
      if (buy.date < known.date) known.date = buy.date;
    } else {
      const { person, role, date, shares, value } = buy;
      found.set(person, { person, name: personName(buy.name, market), title: buy.title && calm(buy.title), role, date, shares, value });
    }
  }
  return [...found.values()].sort((a, b) => a.date.localeCompare(b.date) || b.value - a.value);
}
