"use client";

import type { Item } from "@/lib/types";
import { Package } from "lucide-react";
import { useI18n } from "@/lib/i18n";
import { ItemCard } from "./item-card";

export function ItemGrid({ items }: { items: Item[] }) {
  const { t } = useI18n();
  if (items.length === 0) {
    return (
      <div className="flex flex-col items-center border border-tan bg-sand p-10 text-center text-ink">
        <Package size={32} aria-hidden="true" className="mb-2 text-coffee" />
        <p className="font-semibold">{t("browse.empty")}</p>
        <p className="mt-1 text-sm text-coffee">{t("browse.emptyBody")}</p>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {items.map((item) => (
        <ItemCard key={item.id} item={item} />
      ))}
    </div>
  );
}
