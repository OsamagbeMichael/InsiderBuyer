"use client";

import { useState } from "react";

/** Gathers the reports under one clip, or spreads them out. CSS does the moving; this only names the state. */
export function Clip({ children, cols, caption }: { children: React.ReactNode; cols: number; caption?: string }) {
  const [state, setState] = useState<"arriving" | "clipped" | "open">("arriving");
  const clipped = state === "clipped";

  return (
    <div className="reports" data-reports={state}>
      <div className="relative">
        <ul className="stage" style={{ "--cols": cols } as React.CSSProperties}>
          {children}
          <li aria-hidden role="presentation" className="clip pointer-events-none absolute inset-x-0 flex justify-center">
            <svg width="130" height="80" viewBox="0 0 150 92">
              <path d="M48 40 L58 6 H92 L102 40" fill="none" stroke="#10272a" strokeWidth="6" strokeLinejoin="round" />
              <path d="M20 36 H130 L144 86 H6 Z" fill="#ff7a3c" />
              <path d="M6 80 H144 V88 H6 Z" fill="#d4470c" />
            </svg>
          </li>
        </ul>
      </div>
      <div className="mt-5 flex min-h-11 flex-wrap items-center justify-between gap-x-6">
        <button type="button" onClick={() => setState(clipped ? "open" : "clipped")} className="min-h-11 cursor-pointer underline underline-offset-4 hover:no-underline">
          {clipped ? "Spread them out" : "Clip them together"}
        </button>
        {caption && <p>{caption}</p>}
      </div>
    </div>
  );
}
