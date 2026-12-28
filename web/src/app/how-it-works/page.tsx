import { markets } from "@/lib/clusters";

export const revalidate = 3600;
export const metadata = { title: "How it works" };

const sections = (nigeria: boolean) => [
  ["What counts as a cluster", "Three or more different directors or executives of one company buy its shares within seven days of the first purchase. One person buying five times counts once."],
  ["What is left out", (nigeria ? "Purchases under $10,000 (₦1 million in Nigeria)" : "Purchases under $10,000") + ", trades scheduled in advance, free shares given as pay, and days when everyone paid one identical price, which is usually the company selling new shares."],
  ["United States and Canada", "Form 4 filings from the US SEC, from January 2023. Canadian companies appear only if they also report to the SEC."],
  ...(nigeria ? [["Nigeria", "Insider notices from the Nigerian Exchange, from January 2023. Each notice is a PDF. The listed trades must add up to the stated total and the prices must agree. Scanned pages are read by an AI model first, and each number must appear twice on the page. If anything disagrees, the notice is left out."]] : []),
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
