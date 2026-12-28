import type { Cluster } from "@/lib/clusters";
import { companyName, money, shortDate } from "@/lib/format";
import { Reports } from "./reports";

/** A company's name, what happened, and its reports. Used by the country page and the company page. */
export function Company({ cluster: c, heading: Heading }: { cluster: Cluster; heading: "h1" | "h2" }) {
  return (
    <>
      <Heading className="text-3xl leading-tight font-extrabold tracking-tight text-balance sm:text-4xl">
        {companyName(c.company)}{c.ticker && <span className="font-normal"> {c.ticker}</span>}
      </Heading>
      <p className="mt-2 mb-6 text-lg">
        {c.people} insiders bought {money(c.total, c.currency)} of shares {c.start === c.end ? "on" : `between ${shortDate(c.start)} and`} {shortDate(c.end, true)}.
        {c.samePrice && " Everyone paid exactly the same price, so the deal may have been arranged."}
      </p>
      <Reports key={c.slug} buys={c.buys} market={c.market} currency={c.currency} />
    </>
  );
}
