import { calm, money, people, personName, shortDate, type Buy, type Market } from "./format";

export type Sale = { person: string; name: string; title: string | null; planned: boolean | null; value: number; from: string; to: string; url: string };
export type Fall = { high: number; on: string; paid: number; below: number };
export type Figures = {
  currency: string;
  day: string; // newest balance sheet
  year?: string; // end of the last full year
  profit?: number;
  profit_before?: number;
  sales?: number;
  sales_before?: number;
  cash?: number;
  owes?: number;
  cash_flow?: number; // last 12 months
  profit_12m?: number;
  good_years?: [good: number, of: number];
};
export type RunUp = { change: number; usual: number; to: string };
export type Habit = { habit: number; first: number; again: number };
export type News = { since: string; items: { kind: keyof typeof NEWS; date: string; url: string }[] };
export type Owner = { name: string; percent: number; filed: string; url: string };
type Multiples = { to_profit?: number; to_sales?: number; to_book?: number };
export type Value = Multiples & { price?: number; on?: string; worth?: number; usual?: Multiples; lender: boolean; earned?: number; usual_earned?: number };
export type Report = { form: string; filed: string; url: string; risks: boolean | null };

export type Checkable = {
  market: Market;
  currency: string;
  buys: Buy[];
  sales: Sale[] | null;
  fall: Fall | null;
  figures: Figures | null;
  report: Report | null;
  ticker: string | null;
  runUp: RunUp | null;
  habit: Habit | null;
  news: News | null;
  owners: Owner[] | null;
  value: Value | null;
};
export type Row = { name: string; detail?: string; note: string; amount?: string; url: string };
export type Check = { question: string; answer: string; link?: { text: string; url: string }; more?: { label: string; rows: Row[] } };
export type Group = { title: string; checks: Check[] };

const STALE_DAYS = 400; // a company that has reported nothing for this long gets no "how long will the cash last"

const isFresh = (f: Figures, today: Date) => today.getTime() - Date.parse(f.day) <= STALE_DAYS * 86_400_000;

/** Pesos and Canadian dollars also use "$", so anything but US dollars and naira is written out: MXN 14.1B. */
function amount(value: number, currency: string, compact = true): string {
  if (currency === "USD" || currency === "NGN") return money(value, currency, compact);
  return `${currency} ${new Intl.NumberFormat("en", compact ? { notation: "compact", maximumFractionDigits: 1 } : { maximumFractionDigits: 2 }).format(value)}`;
}

function list(parts: string[]): string {
  return parts.length < 2 ? parts.join("") : `${parts.slice(0, -1).join(", ")} and ${parts.at(-1)}`;
}

const upper = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

export function whoBought(buys: Buy[], market: Market): string {
  const roles = people(buys, market).map((p) => p.role);
  const count = (role: Buy["role"]) => roles.filter((r) => r === role).length;
  const chiefs = count("ceo") + count("cfo") + count("both");
  const some = (n: number, one: string, many: string) => (n === 0 ? [] : [n === 1 ? one : `${n} ${many}`]);
  const other = chiefs ? "other " : "";
  return `${upper(list([
    ...some(count("ceo"), "the chief executive", "chief executives"),
    ...some(count("cfo"), "the finance chief", "finance chiefs"),
    ...some(count("both"), "one person who is both chief executive and finance chief", "people who are both chief executive and finance chief"),
    ...some(count("executive"), chiefs ? "another executive" : "one executive", `${other}executives`),
    ...some(count("director"), "one director", "directors"),
  ]))}.`;
}

export function whoSold(sales: Sale[], currency: string): string {
  if (!sales.length) return "We found no insider sales within 30 days of these purchases.";
  const total = (rows: Sale[]) => rows.reduce((sum, s) => sum + s.value, 0);
  const sellers = new Set(sales.map((s) => s.person)).size;
  const scheduled = sales.filter((s) => s.planned);
  const unstated = sales.filter((s) => s.planned === null);
  const answer = `${sellers === 1 ? "One insider" : `${sellers} insiders`} sold ${money(total(sales), currency)} of shares within 30 days.`;
  if (scheduled.length === sales.length) return `${answer} All of it was scheduled in advance.`;
  if (unstated.length === sales.length) return `${answer} The filings don’t say if it was scheduled in advance.`;
  if (scheduled.length) return `${answer} ${money(total(scheduled), currency)} of it was scheduled in advance.`;
  return unstated.length ? answer : `${answer} None of it was marked as scheduled in advance.`;
}

export function health(f: Figures): string | undefined {
  const said: string[] = [];
  const show = (value: number) => amount(Math.abs(value), f.currency);
  const moved = (now: number, before: number) => (show(now) === show(before) ? ", the same as the year before" : `, ${now > before ? "up" : "down"} from ${show(before)}`);
  if (f.year && f.profit !== undefined) {
    const { sales, sales_before: salesBefore, profit, profit_before: before } = f;
    const year = `in the year to ${shortDate(f.year, true)}`;
    if (sales) said.push(`Sales were ${show(sales)} ${year}${salesBefore ? moved(sales, salesBefore) : ""}.`);
    const result = profit < 0 ? `It lost ${show(profit)}` : `It made a profit of ${show(profit)}`;
    const compared =
      before === undefined ? "" : profit < 0 !== before < 0 ? `, after ${before < 0 ? "a loss" : "a profit"} of ${show(before)} the year before` : moved(Math.abs(profit), Math.abs(before));
    said.push(`${result}${sales ? "" : ` ${year}`}${compared}.`);
  }
  const holds = [f.cash !== undefined && `had ${show(f.cash)} in cash`, f.owes !== undefined && `owed ${show(f.owes)} in total`].filter((part) => part !== false);
  if (holds.length) said.push(`On ${shortDate(f.day, true)} it ${list(holds)}.`);
  return said.length ? said.join(" ") : undefined;
}

export function runway(f: Figures, today: Date): string | undefined {
  if (f.cash === undefined || f.cash_flow === undefined) return;
  if (!isFresh(f, today)) return;
  const day = shortDate(f.day, true);
  if (f.cash_flow >= 0) return `Its business brought in ${amount(f.cash_flow, f.currency)} more cash than it used in the 12 months to ${day}.`;
  const months = Math.floor(f.cash / (-f.cash_flow / 12));
  const lasts =
    months < 1 ? "less than a month" : months === 1 ? "about a month" : months < 24 ? `about ${months} months` : months < 120 ? `about ${Math.floor(months / 12)} years` : "more than 10 years";
  return `Its business used ${amount(-f.cash_flow, f.currency)} more cash than it brought in over 12 months. At that pace its cash lasts ${lasts} from ${day}, unless it raises more.`;
}

export function priceFall(fall: Fall): string {
  const paid = `Insiders paid ${money(fall.paid, "USD", false)} a share on average`;
  if (fall.below < 0.05) return `${paid}, close to the highest price of the year before.`;
  return `${paid}, at least ${Math.floor(fall.below * 100)}% below the highest price of the year before: ${money(fall.high, "USD", false)} on ${shortDate(fall.on, true)}.`;
}

const percent = (part: number) => `${Math.round(Math.abs(part) * 100).toLocaleString("en")}%`;
const moved = (part: number) => (Math.abs(part) < 0.005 ? "barely moved" : `${part > 0 ? "rose" : "fell"} ${percent(part)}`);

export function runUp(r: RunUp): string {
  return `The price ${moved(r.change)} in the year to ${shortDate(r.to, true)}, while the typical US-listed company ${moved(r.usual)}.`;
}

export function habits({ habit, first, again }: Habit): string {
  const all = habit + first + again;
  const some = (n: number) => (n === all ? `all ${n}` : `${n} of the ${all}`);
  const routine = habit
    ? `Yes, for ${some(habit)}. They bought in the same month in each of the two years before, so it may be routine.`
    : "It doesn’t look like it. Nobody here buys in the same month every year.";
  return first ? `${routine} For ${some(first)}, this is the first purchase since our records start in January 2023.` : routine;
}

/** What each kind of announcement means, most serious first. The answer lists them in this order. */
const NEWS = {
  bankruptcy: "reported a bankruptcy",
  accounts: "said some of its past accounts can’t be relied on",
  listing: "reported a problem with, or a change to, its stock exchange listing",
  control: "reported a change in who controls it",
  debt: "reported a debt that may have to be repaid early",
  cyber: "reported a cyber attack",
  writedown: "cut the value of something it owns",
  restructuring: "announced the cost of closing or shrinking part of the business",
  auditor: "changed its auditor",
  offering: "filed to sell new shares or bonds",
  shares: "sold new shares privately",
  deal: "finished buying or selling a business or large assets",
  agreement: "signed a major agreement",
  people: "announced a change to its leaders or their pay",
  results: "reported its results",
};

export function whatHappened(news: News): string {
  const since = shortDate(news.since, true);
  const kinds = (Object.keys(NEWS) as (keyof typeof NEWS)[]).filter((kind) => news.items.some((item) => item.kind === kind));
  return kinds.length ? `Since ${since} it ${list(kinds.map((kind) => NEWS[kind]))}.` : `It has announced nothing major since ${since}.`;
}

const BIG = 5; // percent of a company. Above this, an investor must tell the SEC
const ALL = 99; // nobody owns all of a listed company: it is one class of shares (Tyson), or a finished takeover
const bigOwners = (owners: Owner[]) => owners.filter((o) => o.percent >= BIG && o.percent < ALL).sort((a, b) => b.percent - a.percent);

export function whoOwns(owners: Owner[]): string {
  const [largest, ...rest] = bigOwners(owners);
  const stake = `${Math.round(largest.percent * 10) / 10}%`;
  return rest.length
    ? `We found ${rest.length + 1} investors who reported owning ${BIG}% or more. The largest is ${calm(largest.name)}, with ${stake}.`
    : `We found one investor who reported owning ${BIG}% or more: ${calm(largest.name)}, with ${stake}.`;
}

export function reliable(f: Figures, v: Value | null): string | undefined {
  const said: string[] = [];
  if (f.good_years) {
    const [good, of] = f.good_years;
    said.push(`It made a profit in ${good === of ? `each of its last ${of} years` : good === 0 ? `none of its last ${of} years` : `${good} of its last ${of} years`}.`);
  }
  if (v?.earned !== undefined) {
    const dollars = (n: number) => money(Math.abs(n), "USD", false);
    const usual = v.usual_earned === undefined ? "" : ` The typical ${v.lender ? "bank, broker or insurer" : "company"} in our list ${v.usual_earned < 0 ? "lost" : "earned"} ${dollars(v.usual_earned)}.`;
    said.push(`Over the last 12 months it ${v.earned < 0 ? "lost" : "earned"} ${dollars(v.earned)} for every $100 of what it owns.${usual}`);
  }
  return said.length ? said.join(" ") : undefined;
}

export function price(v: Value, f: Figures | null): string | undefined {
  if (v.price === undefined || !v.on || !v.worth) return;
  const times = (n: number) => (n > 100 ? "more than 100 times" : n < 0.05 ? "less than 0.1 times" : `${n < 10 ? Math.round(n * 10) / 10 : Math.round(n)} times`);
  const loss = f?.profit_12m !== undefined && f.profit_12m < 0;
  const [key, against] = v.to_profit ? (["to_profit", "its profit over the last 12 months"] as const)
    : loss && v.to_sales ? (["to_sales", "its sales over the last 12 months"] as const)
    : loss && v.to_book ? (["to_book", "what it owns minus what it owes"] as const) : [];
  if (!key) return;
  const usual = v.usual?.[key];
  return [
    `At ${money(v.price, "USD", false)} a share on ${shortDate(v.on, true)}, the whole company was valued at ${money(v.worth, "USD")}.`,
    `That is ${times(v[key]!)} ${against}.`,
    ...(usual ? [`The typical ${v.lender ? "bank, broker or insurer" : "company"} in our list is at ${times(usual)}.`] : []),
    ...(loss ? ["It made a loss, so its price can’t be compared with a profit."] : []),
    ...(key === "to_profit" && v[key]! < 5 ? ["A number this low can mean the profit came from a one-off, such as selling part of the business."] : []),
  ].join(" ");
}

function risks(report: Report): Pick<Check, "answer" | "link"> {
  const filed = shortDate(report.filed, true);
  if (report.risks) return { answer: `The company lists its own risks in its annual report, filed ${filed}.`, link: { text: "Read the risks", url: report.url } };
  const link = { text: "Open the annual report", url: report.url };
  if (report.risks === false) return { answer: `Small companies don’t have to list their risks, and this one didn’t in its annual report, filed ${filed}.`, link };
  return { answer: `Its latest annual report was filed ${filed}.`, link };
}

export type Glance = { label: string; text: string };

/** The page in three lines, for someone deciding whether to read on. Facts only: it never says good or bad. */
export function glance(c: Checkable, today = new Date()): Glance[] {
  const { habit: h, fall, figures: f } = c;
  const said: Glance[] = [];
  if (h) said.push({ label: "Buys every year", text: !h.habit ? "Nobody" : h.first + h.again ? `${h.habit} of ${h.habit + h.first + h.again}` : `All ${h.habit}` });
  if (fall) said.push({ label: "Price paid", text: fall.below < 0.05 ? "Close to the year’s high" : `At least ${Math.floor(fall.below * 100)}% below the year’s high` });
  if (f?.profit_12m && isFresh(f, today)) said.push({ label: "Last 12 months", text: `${f.profit_12m < 0 ? "Lost" : "Made"} ${amount(Math.abs(f.profit_12m), f.currency)}` });
  return said;
}

const sellers = (sales: Sale[], market: Market, currency: string): Row[] =>
  sales.map((s) => ({
    name: personName(s.name, market),
    detail: s.title ? calm(s.title) : undefined,
    note: `${s.from === s.to ? shortDate(s.to, true) : `${shortDate(s.from)} to ${shortDate(s.to, true)}`}${s.planned ? ", scheduled in advance" : ""}`,
    amount: money(s.value, currency),
    url: s.url,
  }));

const SHORTS = "https://otce.finra.org/otce/equityShortInterest";

/** Every question we can answer for this cluster, in groups. A question without an answer is left out, and so is an empty group. */
export function checks(c: Checkable, today = new Date()): Group[] {
  const f = c.figures;
  const fresh = f && isFresh(f, today);
  const answered = (question: string, answer: string | null | undefined | false, extra?: Omit<Check, "question" | "answer">): Check[] =>
    answer ? [{ question, answer, ...extra }] : [];
  const before = [c.runUp && runUp(c.runUp), c.fall && priceFall(c.fall)].filter(Boolean).join(" ");
  const owners = bigOwners(c.owners ?? []);

  return [
    {
      title: "The insiders",
      checks: [
        ...answered("Who bought?", whoBought(c.buys, c.market)),
        ...answered("Is buying a habit for them?", c.habit && habits(c.habit)),
        ...answered("Was anyone selling?", c.sales && whoSold(c.sales, c.currency),
          c.sales?.length ? { more: { label: "See who sold", rows: sellers(c.sales, c.market, c.currency) } } : {}),
      ],
    },
    {
      title: "The share price",
      checks: [
        ...answered("What had the price done?", before),
        ...answered("Is it cheap or expensive?", c.value && price(c.value, f)),
        ...answered("Is anyone betting against it?", c.market !== "NG" && c.ticker && "FINRA counts the shares sold by people expecting a fall, twice a month. Its terms don’t let us copy the numbers.",
          { link: { text: `Search for ${c.ticker} at FINRA`, url: SHORTS } }),
      ],
    },
    {
      title: "The company",
      checks: [
        ...answered("Is the company healthy?", f && health(f)),
        ...answered("Does it make money reliably?", f && fresh && reliable(f, c.value)),
        ...answered("Is it running out of money?", f && runway(f, today)),
        ...answered("What has it announced lately?", c.news && whatHappened(c.news),
          c.news?.items.length ? { more: { label: "See the announcements", rows: c.news.items.map(({ kind, date, url }) => ({ name: upper(NEWS[kind]), note: shortDate(date, true), url })) } } : {}),
        ...answered("Do big investors own it?", owners.length > 0 && whoOwns(owners),
          owners.length > 1 ? { more: { label: "See who owns it", rows: owners.map((o) => ({ name: calm(o.name), note: `Reported ${shortDate(o.filed, true)}`, amount: `${Math.round(o.percent * 10) / 10}%`, url: o.url })) } }
            : { link: owners[0] && { text: "Open the filing", url: owners[0].url } }),
        ...(c.report ? [{ question: "What could go wrong?", ...risks(c.report) }] : []),
      ],
    },
  ].filter((group) => group.checks.length > 0);
}
