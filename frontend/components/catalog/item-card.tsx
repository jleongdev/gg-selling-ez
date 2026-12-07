"use client";

import Link from "next/link";
import { Calendar, Check, Store } from "lucide-react";
import type { Item } from "@/lib/types";
import { effectivePrice, isSold, localizedItem, parseImages } from "@/lib/items";
import { conditionLabel, formatDate, formatMYR } from "@/lib/format";
import { useI18n } from "@/lib/i18n";

export function ItemCard({ item }: { item: Item }) {
  const { locale, t } = useI18n();
  const [cover] = parseImages(item);
  const { name, condition } = localizedItem(item, locale);
  const sold = isSold(item);
  const hasDiscount = item.discounted_price != null && item.discounted_price < item.price;

  return (
    <Link
      href={`/items/${item.item_id ?? item.id}`}
      className="block border border-tan bg-sand transition-colors hover:border-bark"
    >
      <div className="relative aspect-square overflow-hidden border-b border-tan bg-cream">
        {cover ? (
          <img src={cover} alt={name} className="h-full w-full object-cover" />
        ) : (
          <div className="flex h-full w-full items-center justify-center text-sm text-coffee">
            {t("card.noPhoto")}
          </div>
        )}
        {sold && (
          <span className="absolute left-0 top-0 inline-flex items-center gap-1 bg-coffee px-2 py-1 text-xs font-bold uppercase text-cream">
            <Check size={12} aria-hidden="true" />
            {t("browse.sold")}
          </span>
        )}
      </div>
      <div className="p-3">
        <h3 className="truncate font-semibold text-ink">{name}</h3>
        <div className="mt-1 flex items-baseline gap-2">
          <span className={`text-lg font-bold text-ink`}>
            {formatMYR(effectivePrice(item))}
          </span>
          {hasDiscount && (
            <span className="text-sm text-coffee line-through">{formatMYR(item.price)}</span>
          )}
        </div>
        <div className="mt-1 flex items-center gap-1 text-xs text-coffee">
          <Calendar size={12} aria-hidden="true" className="shrink-0" />
          <span>
            {conditionLabel(condition, locale)} · {formatDate(item.created_at, locale)}
          </span>
        </div>
        <div className="mt-1 flex items-center gap-1 text-xs text-coffee">
          <Store size={12} aria-hidden="true" className="shrink-0" />
          <span className="truncate">
            {item.seller_display_name
              ? t("card.soldBy", { name: item.seller_display_name })
              : t("card.consignment")}
          </span>
        </div>
      </div>
    </Link>
  );
}
