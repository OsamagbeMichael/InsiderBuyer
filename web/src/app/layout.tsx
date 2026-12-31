import type { Metadata } from "next";
import { Courier_Prime, Schibsted_Grotesk } from "next/font/google";
import Form from "next/form";
import Link from "next/link";
import "./globals.css";

const schibsted = Schibsted_Grotesk({ subsets: ["latin", "latin-ext"], variable: "--font-schibsted" });
const courier = Courier_Prime({ subsets: ["latin"], weight: ["400", "700"], variable: "--font-courier" });

export const metadata: Metadata = {
  title: { default: "Insider Clusters", template: "%s | Insider Clusters" },
  description: "Companies where three or more insiders bought shares within a week.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${schibsted.variable} ${courier.variable}`}>
      <body className="mx-auto flex min-h-dvh max-w-[96rem] flex-col px-4 font-sans sm:px-8 lg:px-12">
        <header className="flex flex-wrap items-center gap-x-5 gap-y-1 py-5 whitespace-nowrap sm:gap-x-8">
          <Link href="/" className="py-2 font-extrabold sm:text-lg">Insider Clusters</Link>
          <Form action="/search" role="search" className="min-w-0 flex-1">
            <input
              type="search" name="q" required maxLength={80} aria-label="Search companies" placeholder="Company or ticker" enterKeyHint="search" autoComplete="off"
              className="h-11 w-full max-w-sm border border-haze/60 bg-transparent px-3 placeholder:text-haze"
            />
          </Form>
          <nav className="flex gap-5 max-sm:w-full sm:gap-8">
            <Link href="/united-states" className="py-2 underline-offset-4 hover:underline">Companies</Link>
            <Link href="/watchlist" className="py-2 underline-offset-4 hover:underline">Watchlist</Link>
            <Link href="/how-it-works" className="py-2 underline-offset-4 hover:underline">How it works</Link>
          </nav>
        </header>
        <main className="flex-1">{children}</main>
        <footer className="py-8 text-sm text-haze">For research. This is not investment advice.</footer>
      </body>
    </html>
  );
}
