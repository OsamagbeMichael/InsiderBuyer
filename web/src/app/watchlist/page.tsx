import { Watchlist } from "@/components/watchlist";

export const metadata = { title: "Watchlist" };

export default function Page() {
  return (
    <div className="folder min-h-96 p-5 sm:p-8 lg:p-12">
      <div className="max-w-3xl">
        <h1 className="text-4xl leading-[1.02] font-extrabold tracking-[-0.03em] sm:text-5xl">Watchlist</h1>
        <Watchlist />
      </div>
    </div>
  );
}
