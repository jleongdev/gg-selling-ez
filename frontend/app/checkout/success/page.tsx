"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { AlertCircle, CheckCircle, Loader2, MessageCircle, Store } from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { confirmPayment } from "@/lib/chat";
import { ApiError } from "@/lib/errors";
import { serverMessage, useI18n } from "@/lib/i18n";

type Phase = "checking" | "confirmed" | "pending" | "refunded" | "error";

// Stripe redirects here after payment (billing/pay.py and the AI payment
// link). The Stripe webhook normally fulfils the order; confirm-payment is the
// fallback that verifies the session with Stripe if the webhook is late.
export default function CheckoutSuccessPage() {
  const { user, loading } = useAuth();
  const { locale, t } = useI18n();
  const [phase, setPhase] = useState<Phase>("checking");
  const [message, setMessage] = useState("");
  const [itemId, setItemId] = useState<string | null>(null);
  const started = useRef(false);

  useEffect(() => {
    if (loading || started.current) return;
    started.current = true;
    const params = new URLSearchParams(window.location.search);
    const item = params.get("item_id");
    const session = params.get("session_id");
    setItemId(item);

    if (!user) {
      // Payment is done at Stripe; the webhook still fulfils the order.
      setPhase("pending");
      return;
    }

    confirmPayment(item, session)
      .then((result) => {
        if (result.status === "refunded") {
          setPhase("refunded");
          return;
        }
        setPhase(result.status === "pending" ? "pending" : "confirmed");
      })
      .catch((caught) => {
        setPhase("error");
        setMessage(
          serverMessage(locale, caught instanceof ApiError ? caught.message : undefined, t("checkout.verifyFailed")),
        );
      });
  }, [loading, user]);

  return (
    <div className="mx-auto max-w-md py-12">
      {phase === "checking" && (
        <p className="flex items-center gap-2 text-ink">
          <Loader2 size={18} className="animate-spin" aria-hidden="true" />
          {t("checkout.confirming")}
        </p>
      )}

      {(phase === "confirmed" || phase === "pending") && (
        <>
          <h1 className="flex items-center gap-2 text-2xl font-bold text-ink">
            <CheckCircle size={24} aria-hidden="true" />
            {t("checkout.received")}
          </h1>
          <p className="mt-2 text-sm text-coffee">
            {phase === "confirmed"
              ? t("checkout.confirmed")
              : t("checkout.pending")}
          </p>
          <p className="mt-2 text-sm text-coffee">{t("checkout.nextStep")}</p>
        </>
      )}

      {phase === "refunded" && (
        <h1 className="flex items-center gap-2 text-2xl font-bold text-ink">
          <AlertCircle size={24} aria-hidden="true" />
          {t("checkout.refunded")}
        </h1>
      )}

      {phase === "error" && (
        <>
          <h1 className="flex items-center gap-2 text-2xl font-bold text-ink">
            <AlertCircle size={24} aria-hidden="true" />
            {t("checkout.errorTitle")}
          </h1>
          <p className="mt-2 text-sm text-coffee">{message}</p>
          <p className="mt-2 text-sm text-coffee">{t("checkout.errorBody")}</p>
        </>
      )}

      {phase !== "checking" && (
        <div className="mt-6 flex flex-wrap gap-3">
          {itemId && (
            <Link
              href={`/items/${encodeURIComponent(itemId)}/chat`}
              className="btn-primary inline-flex items-center gap-2 px-5 py-2 font-semibold"
            >
              <MessageCircle size={16} aria-hidden="true" />
              {t("checkout.backToChat")}
            </Link>
          )}
          <Link
            href="/browse"
            className="btn-secondary inline-flex items-center gap-2 px-5 py-2 font-semibold"
          >
            <Store size={16} aria-hidden="true" />
            {t("checkout.keepBrowsing")}
          </Link>
        </div>
      )}
    </div>
  );
}
