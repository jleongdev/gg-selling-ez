import Link from "next/link";
import { Store, XCircle } from "lucide-react";

// Stripe Checkout's cancel_url (billing/pay.py).
export default function CheckoutCancelPage() {
  return (
    <div className="mx-auto max-w-md py-12">
      <h1 className="flex items-center gap-2 text-2xl font-bold text-ink">
        <XCircle size={24} aria-hidden="true" />
        Checkout cancelled
      </h1>
      <p className="mt-2 text-sm text-coffee">
        You were not charged. The item stays available until someone buys it.
      </p>
      <Link
        href="/browse"
        className="btn-primary mt-6 inline-flex items-center gap-2 px-5 py-2 font-semibold"
      >
        <Store size={16} aria-hidden="true" />
        Back to catalog
      </Link>
    </div>
  );
}
