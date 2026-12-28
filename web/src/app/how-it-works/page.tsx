import { markets } from "@/lib/clusters";

export const revalidate = 3600;
export const metadata = { title: "How it works" };

const sections = (nigeria: boolean) => [
  ["What counts as a cluster", "Three or more different directors or executives of one company buy its shares within seven days of the first purchase. One person buying five times counts once."],
  ["What is left out", (nigeria ? "Purchases under $10,000 (₦1 million in Nigeria)" : "Purchases under $10,000") + ", trades scheduled in advance, free shares given as pay, and days when everyone paid one identical price, which is usually the company selling new shares."],
  ["United States and Canada", "Form 4 filings from the US SEC, from January 2023. Canadian companies appear only if they also report to the SEC."],
  ...(nigeria ? [["Nigeria", "Insider notices from the Nigerian Exchange, from January 2023. Each notice is a PDF. The listed trades must add up to the stated total and the prices must agree. Scanned pages are read by an AI model first, and each number must appear twice on the page. If anything disagrees, the notice is left out."]] : []),
  ["Was anyone selling", "Sales by directors and executives of the same company, from 30 days before the purchases to 30 days after. Some people sell only to pay the tax on shares they were given, and the filing doesn’t always say so."],
  ["Company numbers", "Sales, profit, cash and what it owes come from the company’s own reports to the SEC. Cash includes short-term investments, and what it owes includes every bill as well as loans. Banks, brokers and insurers hold other people’s money, so their cash and debts are left out. A number we can’t read is left out."],
  ["How long the cash lasts", "Cash divided by what the business used over the last 12 months. It ignores new loans, new shares, equipment and long-term investments, so treat it as a rough guide."],
  ["Had the price fallen", "The average price insiders paid, against the highest close in the year before, adjusted for share splits. Prices come from the SEC’s fails-to-deliver files, which skip some days, so the real fall can be bigger. If a drop might only be a split, we say nothing."],
  ["Do clusters beat the market?", "Not proven. We tested 809 US and Canadian clusters since 2023. Six months later they had done 1.2 percentage points worse than companies of similar size, after costs. The margin of error runs from 5.1 worse to 2.6 better."],
  ["What it can’t tell you", "Why someone bought, or what the share price will do next. Companies make mistakes in their filings, so open the source before relying on a number."],
];

export default async function Page() {
  const shown = sections((await markets()).includes("NG"));
  return (
    <>
      <h1 className="pt-6 text-5xl font-extrabold tracking-[-0.03em] sm:text-6xl">How it works</h1>
      <dl className="mt-8">
        {shown.map(([title, text]) => (
          <div key={title} className="grid gap-x-14 gap-y-2 py-6 sm:grid-cols-[2fr_5fr]">
            <dt className="text-xl font-bold">{title}</dt>
            <dd className="text-lg text-pretty">{text}</dd>
          </div>
        ))}
      </dl>
    </>
  );
}
