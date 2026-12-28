import Link from "next/link";

export default function NotFound() {
  return (
    <div className="py-16">
      <h1 className="text-4xl font-extrabold">This page doesn’t exist</h1>
      <Link href="/" className="mt-6 inline-flex min-h-11 items-center bg-orange px-5 font-semibold text-petrol hover:bg-chalk">See the latest clusters</Link>
    </div>
  );
}
