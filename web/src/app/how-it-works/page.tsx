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
  ["What the price had done", "The change over the year before the purchases, beside a typical US-listed company: the one in the middle when all those we have prices for are lined up in order. Then the average price insiders paid, against the highest close in the year before, adjusted for share splits. Prices come from the SEC’s fails-to-deliver files, which skip some days, so the real fall can be bigger. They also arrive a few weeks late, so each answer gives its date. If a drop might only be a split, we say nothing."],
  ["Buying as a habit", "Someone who also bought in the same calendar month in each of the two years before. Research on US insiders found that such routine purchases say less about what comes next than unplanned ones. We only look at people with a long enough record here."],
  ["Cheap or expensive", "The share price times the number of shares, against profit over the last 12 months. After a loss we use sales, or for banks and insurers what they own minus what they owe. The typical company is the middle one in our own list, not the whole market. A low number is not always a bargain."],
  ["Making money reliably", "How many of the last five years ended in a profit, and the profit over the last 12 months for every $100 of what the company owns."],
  ["What it has announced", "The 8-K announcements US companies must file, over the last 90 days. We name the type of news and link to it. We don’t judge whether it is good or bad."],
  ["Big investors", "Anyone who owns 5% or more must tell the SEC. We read these filings since December 2024, up to ten for each company, so an older stake can be missing. Special share classes, such as a founder’s class B, are left out."],
  ["Betting against a company", "FINRA publishes these numbers twice a month, but its terms don’t allow copying them, so we link to its search page."],
  ["Do clusters beat the market?", "Not proven. We tested 809 US and Canadian clusters since 2023. Six months later they had done 1.2 percentage points worse than companies of similar size, after costs. The margin of error runs from 5.1 worse to 2.6 better."],
  ["What it can’t tell you", "Why someone bought, or what the share price will do next. Companies make mistakes in their filings, so open the source before relying on a number. Of these facts we tested only the clusters themselves, so none of the others is a proven signal."],
  ["Your watchlist", "It is saved in your browser, with no account. To look for new clusters, your browser asks our site about the companies on it. We don’t store that list."],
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
