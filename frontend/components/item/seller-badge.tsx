"use client";

import type { Item } from "@/lib/types";
import { Store } from "lucide-react";
import { useI18n } from "@/lib/i18n";

interface SellerBadgeProps {
  item: Item;
}

export default function SellerBadge({ item }: SellerBadgeProps) {
  const { t } = useI18n();
  const name =
    item.seller_display_name ??
    (item.seller_username ? `@${item.seller_username}` : null);

  return (
    <div className="border border-tan bg-sand px-4 py-3">
      <div className="flex items-center gap-1 text-xs font-semibold uppercase tracking-wide text-coffee">
        <Store size={13} aria-hidden="true" />
        {t("item.seller")}
      </div>
      <div className="mt-1 text-sm font-semibold text-ink">
        {name ?? t("item.anonymousSeller")}
      </div>
    </div>
  );
}
