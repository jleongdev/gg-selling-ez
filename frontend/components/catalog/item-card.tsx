"use client";

import Link from "next/link";
import type { Item } from "@/lib/types";
import { effectivePrice, isSold, localizedItem, parseImages } from "@/lib/items";
import { conditionLabel, formatDate, formatMYR } from "@/lib/format";

export function ItemCard({ item }: { item: Item }) {
  const [cover] = parseImages(item);
  const { name, condition } = localizedItem(item, "en");
  const sold = isSold(item);
  const hasDiscount = item.discounted_price != null && item.discounted_price < item.price;

  return (
    <Link
      href={`/items/${item.item_id ?? item.id}`}
      className="block border border-tan bg-sand transition-colors hover:border-bark"
    >
      <div className="relative aspect-square overflow-hidden border-b border-tan bg-cream">
        {cover ? (
          // eslint-disable-next-line @next/next/no-img-element -- CDN images, no next/image config yet
          <img src={cover} alt={name} className="h-full w-full object-cover" />
        ) : (
          <div className="flex h-full w-full items-center justify-center text-sm text-coffee">
            No photo
          </div>
        )}
        {sold && (
          <span className="absolute left-0 top-0 bg-coffee px-2 py-1 text-xs font-bold uppercase text-cream">
            Sold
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
        <div className="mt-1 text-xs text-coffee">
          {conditionLabel(condition)} · {formatDate(item.created_at)}
        </div>
        <div className="mt-1 truncate text-xs text-coffee">
          {item.seller_display_name ? `Sold by ${item.seller_display_name}` : "Consignment item"}
        </div>
      </div>
    </Link>
  );
}
