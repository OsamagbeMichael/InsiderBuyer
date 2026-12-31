/** The reports arrive under one clip, then spread out, because buying together is what makes a cluster. CSS does the moving. */
export function Clip({ children, cols, caption }: { children: React.ReactNode; cols: number; caption?: string }) {
  return (
    <div className="reports">
      <ul className="stage relative" style={{ "--cols": cols } as React.CSSProperties}>
        {children}
        <li aria-hidden role="presentation" className="clip pointer-events-none absolute inset-x-0 flex justify-center">
          <svg width="130" height="80" viewBox="0 0 150 92">
            <path d="M48 40 L58 6 H92 L102 40" fill="none" stroke="#10272a" strokeWidth="6" strokeLinejoin="round" />
            <path d="M20 36 H130 L144 86 H6 Z" fill="#ff7a3c" />
            <path d="M6 80 H144 V88 H6 Z" fill="#d4470c" />
          </svg>
        </li>
      </ul>
      {caption && <p className="mt-4 text-right">{caption}</p>}
    </div>
  );
}
