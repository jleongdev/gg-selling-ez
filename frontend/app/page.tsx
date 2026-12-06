import Link from "next/link";
export default function LandingPage() {
  return (
    <div className="flex flex-col items-center gap-10 py-20 text-center">
      <div>
        <h1 className="text-4xl font-bold text-ink sm:text-5xl">
          gg-selling-ezzzzzzzzzzzzzz
        </h1>
        <p className="mx-auto mt-4 max-w-xl text-lg text-coffee">
          Browse second-hand items, haggle with an AI seller, and pay securely
          with Stripe.
        </p>
      </div>

      <div className="flex flex-col gap-3 sm:flex-row">
        <Link
          href="/login"
          className="btn-primary px-10 py-3 text-lg font-semibold"
        >
          Sign in
        </Link>
        <Link
          href="/register"
          className="btn-secondary px-10 py-3 text-lg font-semibold"
        >
          Register
        </Link>
      </div>

      <Link
        href="/browse"
        className="text-sm font-medium text-coffee underline hover:text-ink"
      >
        Browse items without an account &rarr;
      </Link>
    </div>
  );
}
