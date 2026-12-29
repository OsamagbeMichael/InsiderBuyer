"use client";

import { add, parse, remove, type Saved } from "@/lib/saved";
import { change, useSavedText } from "@/lib/watchlist";

export function SaveButton({ entry }: { entry: Saved }) {
  const saved = parse(useSavedText() ?? null).some((e) => e.key === entry.key);
  return (
    <button
      type="button"
      onClick={() => change((list) => (saved ? remove(list, entry.key) : add(list, entry)))}
      className="min-h-11 cursor-pointer underline underline-offset-4 hover:no-underline"
    >
      {saved ? "Remove from watchlist" : "Add to watchlist"}
    </button>
  );
}
