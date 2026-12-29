import { newestOf } from "@/lib/clusters";
import { MOST, toSaved } from "@/lib/saved";

/** /api/newest?company=1318484&company=883980 -> the newest cluster of each, for the watchlist. */
export async function GET(request: Request) {
  const asked = new URL(request.url).searchParams.getAll("company");
  const keys = [...new Set(asked.filter((key) => key && key.length <= 100))].slice(0, MOST);
  const found = keys.length ? await newestOf(keys) : [];
  return Response.json(found.map(toSaved), { headers: { "Cache-Control": "public, s-maxage=3600" } });
}
