import Link from "next/link";
import { LogIn, Play, Send, ShoppingCart, Store } from "lucide-react";
import { AuthCodeForwarder } from "@/components/auth/auth-code-forwarder";

const TELEGRAM_INVITE_URL = "https://t.me/gg_selling_ez_bot";

export default function LandingPage() {
  return (
    <div className="flex flex-col gap-20 py-12">
      <AuthCodeForwarder />
      {/* Hero */}
      <section className="flex flex-col items-center gap-10 text-center">
        <div>
          <h1 className="text-4xl font-bold text-ink sm:text-5xl">
            Buy and sell second-hand items, negotiated by AI
          </h1>
          <p className="mx-auto mt-4 max-w-2xl text-lg text-coffee">
            gg-selling-ez connects buyers with AI-powered sellers who haggle in
            real time, so every deal feels fair and effortless. Browse the
            catalogue, chat with a seller, and pay securely with Stripe. No
            endless back-and-forth — just quick, honest offers.
          </p>
        </div>

        {/* Video placeholder */}
        <div className="aspect-video w-full max-w-3xl border border-tan bg-sand">
          <div className="flex h-full flex-col items-center justify-center gap-2 text-coffee">
            <Play size={40} aria-hidden="true" />
            <span className="text-sm font-semibold">Demo video coming soon</span>
          </div>
        </div>
      </section>

      {/* Start selling / start buying */}
      <section className="text-center">
        <h2 className="text-2xl font-bold text-ink sm:text-3xl">
          Start Selling or Start Buying
        </h2>

        <div className="mx-auto mt-8 grid max-w-3xl gap-6 sm:grid-cols-2">
          <div className="flex flex-col items-center gap-4 border border-tan bg-sand p-8">
            <Store size={32} aria-hidden="true" className="text-coffee" />
            <h3 className="text-xl font-bold text-ink">Start Selling</h3>
            <p className="text-sm text-coffee">
              List your items through our Telegram bot and let the AI handle the
              haggling.
            </p>
            <a
              href={TELEGRAM_INVITE_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="btn-primary inline-flex items-center gap-2 px-8 py-2.5 text-lg font-semibold"
            >
              <Send size={18} aria-hidden="true" />
              Start Selling on Telegram
            </a>
          </div>

          <div className="flex flex-col items-center gap-4 border border-tan bg-sand p-8">
            <ShoppingCart size={32} aria-hidden="true" className="text-coffee" />
            <h3 className="text-xl font-bold text-ink">Start Buying</h3>
            <p className="text-sm text-coffee">
              Sign in to your buyer account, browse the catalogue, and negotiate
              a price.
            </p>
            <Link
              href="/login"
              className="btn-secondary inline-flex items-center gap-2 px-8 py-2.5 text-lg font-semibold"
            >
              <LogIn size={18} aria-hidden="true" />
              Start Buying
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
