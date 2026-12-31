import type { Cluster } from "@/lib/clusters";
import type { Glance } from "@/lib/checks";
import { companyName, money, shortDate } from "@/lib/format";
import { toSaved } from "@/lib/saved";
import { Reports } from "./reports";
import { SaveButton } from "./save-button";

/** A company's name, what happened, and its reports. Used by the country page and the company page. */
export function Company({ cluster: c, heading: Heading, glance = [] }: { cluster: Cluster; heading: "h1" | "h2"; glance?: Glance[] }) {
  return (
    <>
      <Heading className="text-3xl leading-tight font-extrabold tracking-tight text-balance sm:text-4xl">
        {companyName(c.company)}{c.ticker && <span className="font-normal"> {c.ticker}</span>}
      </Heading>
      <p className="mt-2 text-lg">
        {c.people} insiders bought {money(c.total, c.currency)} of shares {c.start === c.end ? "on" : `between ${shortDate(c.start)} and`} {shortDate(c.end, true)}.
        {c.samePrice && " Everyone paid exactly the same price, so the deal may have been arranged."}
      </p>
      {glance.length > 1 && (
        <dl className="mt-4 grid gap-x-8 gap-y-2 text-lg leading-snug sm:grid-cols-3">
          {glance.map(({ label, text }) => (
            <div key={label} className="max-sm:grid max-sm:grid-cols-[2fr_3fr] max-sm:gap-x-4">
              <dt>{label}</dt>
              <dd className="font-bold">{text}</dd>
            </div>
          ))}
        </dl>
      )}
      <div className="mt-1 mb-4"><SaveButton entry={toSaved(c)} /></div>
      <Reports key={c.slug} buys={c.buys} market={c.market} currency={c.currency} />
    </>
  );
}
