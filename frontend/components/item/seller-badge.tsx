import type { Item } from "@/lib/types";

interface SellerBadgeProps {
  item: Item;
}

export default function SellerBadge({ item }: SellerBadgeProps) {
  const name =
    item.seller_display_name ??
    (item.seller_username ? `@${item.seller_username}` : null);

  return (
    <div className="border border-tan bg-sand px-4 py-3">
      <div className="text-xs font-semibold uppercase tracking-wide text-coffee">
        Seller
      </div>
      <div className="mt-1 text-sm font-semibold text-ink">
        {name ?? "Anonymous seller"}
      </div>
      <div className="mt-1 text-xs text-coffee">
        {item.seller_telegram_id
          ? "Telegram seller"
          : name
            ? "Registered seller"
            : "Consignment item"}
      </div>
    </div>
  );
}
