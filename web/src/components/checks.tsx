import type { Check } from "@/lib/checks";
import { calm, money, personName, shortDate, type Market } from "@/lib/format";

const LINK = "inline-block py-1 underline underline-offset-4 hover:no-underline";

/** Questions and answers about the company, from its own filings. */
export function Checks({ checks, market, currency }: { checks: Check[]; market: Market; currency: string }) {
  return (
    <dl className="mt-2">
      {checks.map(({ question, answer, link, sales }) => (
        <div key={question} className="grid gap-x-8 gap-y-1 py-4 sm:grid-cols-[2fr_5fr]">
          <dt className="text-lg leading-snug font-bold">{question}</dt>
          <dd className="text-lg leading-snug text-pretty">
            {answer}
            {link && <> <a href={link.url} target="_blank" rel="noreferrer" className={LINK}>{link.text}</a></>}
            {sales && sales.length > 0 && (
              <details className="mt-1">
                <summary className={`${LINK} cursor-pointer`}>See who sold</summary>
                <ul className="mt-2 bg-paper px-5 py-2 text-base">
                  {sales.map((s, i) => (
                    <li key={i} className="flex items-baseline justify-between gap-4 border-t border-petrol/15 py-3 first:border-t-0">
                      <span className="min-w-0">
                        <span className="font-semibold">{personName(s.name, market)}</span>{s.title && `, ${calm(s.title)}`}
                        <span className="block text-sm">
                          {s.from === s.to ? shortDate(s.to, true) : `${shortDate(s.from)} to ${shortDate(s.to, true)}`}{s.planned && ", scheduled in advance"}
                        </span>
                      </span>
                      <span className="flex shrink-0 gap-4">
                        {money(s.value, currency)}
                        <a href={s.url} target="_blank" rel="noreferrer" className="underline underline-offset-4 hover:no-underline">Filing</a>
                      </span>
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </dd>
        </div>
      ))}
    </dl>
  );
}
