"use client";

import type { Item } from "@/lib/types";
import { Package } from "lucide-react";
import { ItemCard } from "./item-card";

export function ItemGrid({ items }: { items: Item[] }) {
  if (items.length === 0) {
    return (
      <div className="flex flex-col items-center border border-tan bg-sand p-10 text-center text-ink">
        <Package size={32} aria-hidden="true" className="mb-2 text-coffee" />
        <p className="font-semibold">No items found</p>
        <p className="mt-1 text-sm text-coffee">
          Items appear here once sellers list them through the Telegram bot.
        </p>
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
