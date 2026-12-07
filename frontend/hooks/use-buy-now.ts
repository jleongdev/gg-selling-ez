"use client";

import { useCallback, useState } from "react";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth-context";
import { startCheckout } from "@/lib/chat";
import { ApiError } from "@/lib/errors";
import { serverMessage, useI18n } from "@/lib/i18n";
import { queryKeys } from "@/lib/query-keys";

// Buy Now: open a Stripe Checkout session for the item. The backend charges
// the buyer's negotiated price when one exists, else the listed price.
export function useBuyNow(itemId: string, displayedPrice?: number, itemLookupId = itemId) {
  const router = useRouter();
  const { user } = useAuth();
  const { locale, t } = useI18n();
  const queryClient = useQueryClient();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  const buyNow = useCallback(async () => {
    if (pending) return;
    if (!user) {
      router.push(`/login?next=${encodeURIComponent(`/items/${itemId}`)}`);
      return;
    }
    setPending(true);
    setError("");
    try {
      const expectedAmountSen = displayedPrice === undefined ? undefined : Math.round(displayedPrice * 100);
      const { checkout_url } = await startCheckout(itemId, expectedAmountSen);
      window.location.assign(checkout_url);
    } catch (caught) {
      if (caught instanceof ApiError) {
        const changed = (caught.detail as { code?: string } | null)?.code === "checkout_price_changed";
        if (caught.status === 409) {
          await queryClient.invalidateQueries({ queryKey: queryKeys.item(itemLookupId, user.id) });
        }
        setError(
          changed
            ? t("checkout.priceChanged")
            : caught.status === 409
            ? t("checkout.unavailable")
            : caught.status === 401
              ? t("chat.errSession")
              : serverMessage(locale, caught.message, t("checkout.startFailed")),
        );
      } else {
        setError(t("checkout.startFailed"));
      }
      setPending(false);
    }
  }, [displayedPrice, itemId, itemLookupId, pending, queryClient, router, user, locale, t]);

  return { buyNow, pending, error };
}
