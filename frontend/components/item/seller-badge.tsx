import type { Item } from "@/lib/types";
import { Send, Store, User } from "lucide-react";

interface SellerBadgeProps {
  item: Item;
}

export default function SellerBadge({ item }: SellerBadgeProps) {
  const name =
    item.seller_display_name ??
    (item.seller_username ? `@${item.seller_username}` : null);

  const kind = item.seller_telegram_id
    ? { label: "Telegram seller", icon: Send }
    : name
      ? { label: "Registered seller", icon: User }
      : { label: "Consignment item", icon: Store };
  const KindIcon = kind.icon;

  return (
    <div className="border border-tan bg-sand px-4 py-3">
      <div className="flex items-center gap-1 text-xs font-semibold uppercase tracking-wide text-coffee">
        <Store size={13} aria-hidden="true" />
        Seller
      </div>
      <div className="mt-1 text-sm font-semibold text-ink">
        {name ?? "Anonymous seller"}
      </div>
      <div className="mt-1 flex items-center gap-1 text-xs text-coffee">
        <KindIcon size={13} aria-hidden="true" />
        {kind.label}
      </div>
    </div>
  );
}
