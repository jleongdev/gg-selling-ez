import Link from "next/link";

export default function NotFound() {
  return (
    <div className="flex flex-col items-start gap-4 py-16">
      <h1 className="text-2xl font-bold text-ink">Page not found</h1>
      <p className="text-sm text-coffee">
        The page you are looking for does not exist.
      </p>
      <Link href="/browse" className="btn-primary px-5 py-2 font-semibold">
        Back to catalog
      </Link>
    </div>
  );
}
