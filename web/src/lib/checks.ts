import { money, people, shortDate, type Buy, type Market } from "./format";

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
};
export type Report = { form: string; filed: string; url: string; risks: boolean | null };

export type Checkable = {
  market: Market;
  currency: string;
  buys: Buy[];
  sales: Sale[] | null;
  fall: Fall | null;
  figures: Figures | null;
  report: Report | null;
};
export type Check = { question: string; answer: string; link?: { text: string; url: string }; sales?: Sale[] };

const STALE_DAYS = 400; // a company that has reported nothing for this long gets no "how long will the cash last"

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
  if (today.getTime() - Date.parse(f.day) > STALE_DAYS * 86_400_000) return;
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

function risks(report: Report): Pick<Check, "answer" | "link"> {
  const filed = shortDate(report.filed, true);
  if (report.risks) return { answer: `The company lists its own risks in its annual report, filed ${filed}.`, link: { text: "Read the risks", url: report.url } };
  const link = { text: "Open the annual report", url: report.url };
  if (report.risks === false) return { answer: `Small companies don’t have to list their risks, and this one didn’t in its annual report, filed ${filed}.`, link };
  return { answer: `Its latest annual report was filed ${filed}.`, link };
}

/** Every question we can answer for this cluster. One without an answer is left out. */
export function checks(c: Checkable, today = new Date()): Check[] {
  const healthy = c.figures && health(c.figures);
  const lasts = c.figures && runway(c.figures, today);
  return [
    { question: "Who bought?", answer: whoBought(c.buys, c.market) },
    ...(c.fall ? [{ question: "Had the price fallen?", answer: priceFall(c.fall) }] : []),
    ...(c.sales ? [{ question: "Was anyone selling?", answer: whoSold(c.sales, c.currency), sales: c.sales }] : []),
    ...(healthy ? [{ question: "Is the company healthy?", answer: healthy }] : []),
    ...(lasts ? [{ question: "Is it running out of money?", answer: lasts }] : []),
    ...(c.report ? [{ question: "What could go wrong?", ...risks(c.report) }] : []),
  ];
}
