import type { Group } from "@/lib/checks";

const LINK = "inline-block py-1 underline underline-offset-4 hover:no-underline";

/** Questions and answers about the company, from its own filings. */
export function Checks({ groups }: { groups: Group[] }) {
  return groups.map(({ title, checks }) => (
    <section key={title} className="mt-8">
      <h3 className="border-b border-petrol/30 pb-2 text-xl font-bold">{title}</h3>
      <dl>
        {checks.map(({ question, answer, link, more }) => (
          <div key={question} className="grid gap-x-8 gap-y-1 py-4 sm:grid-cols-[2fr_5fr]">
            <dt className="text-lg leading-snug font-semibold">{question}</dt>
            <dd className="text-lg leading-snug text-pretty">
              {answer}
              {link && <> <a href={link.url} target="_blank" rel="noreferrer" className={LINK}>{link.text}</a></>}
              {more && (
                <details className="mt-1">
                  <summary className={`${LINK} cursor-pointer`}>{more.label}</summary>
                  <ul className="mt-2 bg-paper px-5 py-2 text-base">
                    {more.rows.map((row, i) => (
                      <li key={i} className="flex items-baseline justify-between gap-4 border-t border-petrol/15 py-3 first:border-t-0">
                        <span className="min-w-0">
                          <span className="font-semibold">{row.name}</span>{row.detail && `, ${row.detail}`}
                          <span className="block text-sm">{row.note}</span>
                        </span>
                        <span className="flex shrink-0 gap-4">
                          {row.amount}
                          <a href={row.url} target="_blank" rel="noreferrer" className="underline underline-offset-4 hover:no-underline">Filing</a>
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
    </section>
  ));
}
