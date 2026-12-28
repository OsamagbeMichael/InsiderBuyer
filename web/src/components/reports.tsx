import { money, people, shortDate, type Buy, type Market } from "@/lib/format";
import { Clip } from "./clip";

const MOST = 6;
const TILT = [-2.4, 1.8, -1.2, 2.6, -0.8, 0.3];

/** How far sheet i is from the middle of the grid, measured in sheets. */
function toMiddle(i: number, count: number, cols: number) {
  const rows = Math.ceil(count / cols);
  return { x: (cols - 1) / 2 - (i % cols), y: (rows - 1) / 2 - Math.floor(i / cols) };
}

/** The typewriter font has no ₦, so currency signs use the site's font. */
function Typed({ amount }: { amount: string }) {
  const digits = amount.search(/\d/);
  return <><span className="font-sans text-[0.85em]">{amount.slice(0, digits)}</span>{amount.slice(digits)}</>;
}

/** One sheet of paper per insider. With more than six, the largest purchases are shown. */
export function Reports({ buys, market, currency }: { buys: Buy[]; market: Market; currency: string }) {
  const all = people(buys, market);
  const largest = new Set([...all].sort((a, b) => b.value - a.value).slice(0, MOST));
  const sheets = all.filter((p) => largest.has(p));
  const cols = sheets.length === 4 ? 2 : 3;

  return (
    <Clip cols={cols} caption={all.length > MOST ? `The ${MOST} largest of ${all.length}` : undefined}>
      {sheets.map((p, i) => {
        const wide = toMiddle(i, sheets.length, cols);
        const narrow = toMiddle(i, sheets.length, 2);
        return (
          <li
            key={p.person}
            className="sheet flex flex-col bg-paper p-4 @min-[620px]:p-5"
            style={{ "--xw": wide.x, "--yw": wide.y, "--x2": narrow.x, "--y2": narrow.y, "--tilt": `${TILT[i + MOST - sheets.length]}deg` } as React.CSSProperties}
          >
            <p className="line-clamp-2 text-lg leading-tight font-extrabold tracking-tight @min-[620px]:line-clamp-3 @min-[620px]:text-xl" title={p.name}>{p.name}</p>
            {p.title && <p className="mt-1.5 line-clamp-2 text-sm leading-snug" title={p.title}>{p.title}</p>}
            <dl className="mt-auto hidden grid-cols-[auto_1fr] gap-y-1 text-sm @min-[620px]:grid [&>dd]:text-right [&>dd]:font-typed [&>dd]:text-base">
              <dt>Date</dt><dd>{shortDate(p.date)}</dd>
              <dt>Shares</dt><dd>{Math.round(p.shares).toLocaleString("en")}</dd>
              <dt>Average price</dt><dd><Typed amount={money(p.value / p.shares, currency, false)} /></dd>
            </dl>
            <p className="mt-auto text-right font-typed text-2xl leading-none font-bold @min-[620px]:mt-4 @min-[620px]:text-3xl"><Typed amount={money(p.value, currency)} /></p>
          </li>
        );
      })}
    </Clip>
  );
}
