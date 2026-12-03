import Link from "next/link";

export function SiteHeader() {
  return (
    <header className="border-b border-tan bg-sand">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3">
        <Link href="/" className="text-xl font-bold text-ink">
          gg-selling-ez
        </Link>
        <nav className="flex items-center gap-4 text-sm">
          <Link href="/browse" className="font-semibold text-ink hover:underline">
            Browse
          </Link>
          <Link href="/login" className="font-semibold text-ink hover:underline">
            Sign in
          </Link>
          <Link href="/register" className="font-semibold text-ink hover:underline">
            Register
          </Link>
        </nav>
      </div>
    </header>
  );
}
