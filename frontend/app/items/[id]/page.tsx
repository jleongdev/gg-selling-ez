"use client";

import Link from "next/link";
import { use } from "react";

import ItemGallery from "@/components/item/item-gallery";
import SellerBadge from "@/components/item/seller-badge";
import { useItem } from "@/hooks/use-item";
import { ApiError } from "@/lib/errors";
import { formatMYR, formatDate, conditionLabel } from "@/lib/format";
import { effectivePrice, isSold, localizedItem, parseImages } from "@/lib/items";
import type { Item } from "@/lib/types";

interface ItemDetailProps {
  item: Item;
}

function ItemDetail({ item }: ItemDetailProps) {
  const localized = localizedItem(item, "en");
  const images = parseImages(item);
  const price = effectivePrice(item);
  const discounted =
    item.discounted_price !== undefined &&
    item.discounted_price !== null &&
    item.discounted_price < item.price;
  const sold = isSold(item);

  return (
    <div className="grid gap-8 lg:grid-cols-2">
      <ItemGallery images={images} alt={localized.name} />

      <div className="flex flex-col gap-5">
        <div>
          <h1 className="text-2xl font-bold text-ink">{localized.name}</h1>
          <div className="mt-2 flex flex-wrap gap-2 text-sm text-coffee">
            <span className="border border-tan bg-sand px-2 py-1">
              {conditionLabel(item.condition)}
            </span>
            <span className="border border-tan bg-sand px-2 py-1">
              Listed {formatDate(item.created_at)}
            </span>
            {sold && (
              <span className="border border-coffee bg-coffee px-2 py-1 text-cream">
                Sold
              </span>
            )}
          </div>
        </div>

        <div className="flex items-baseline gap-3">
          {discounted && (
            <span className="text-lg text-coffee line-through">
              {formatMYR(item.price)}
            </span>
          )}
          <span className="text-3xl font-bold text-ink">
            {formatMYR(price)}
          </span>
        </div>

        <div className="border border-tan bg-sand p-4">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-coffee">
            Description
          </h2>
          <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-ink">
            {localized.description || "No description provided."}
          </p>
        </div>

        <SellerBadge item={item} />

        {sold ? (
          <button
            type="button"
            disabled
            className="cursor-not-allowed border border-tan bg-cream px-6 py-3 text-center font-semibold text-coffee"
          >
            Sold — negotiation closed
          </button>
        ) : (
          <Link
            href={`/items/${item.item_id ?? item.id}/chat`}
            className="btn-primary block px-6 py-3 text-center font-semibold"
          >
            Negotiate with AI
          </Link>
        )}

        <Link
          href="/browse"
          className="text-sm font-medium text-coffee underline hover:text-ink"
        >
          &larr; Back to catalog
        </Link>
      </div>
    </div>
  );
}

export default function ItemDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const itemId = decodeURIComponent(id ?? "");
  const { data, isPending, isError, error } = useItem(itemId);

  if (isPending) {
    return <p className="text-ink">Loading item…</p>;
  }

  if (isError) {
    const message =
      error instanceof ApiError
        ? error.status === 404
          ? "This item does not exist."
          : error.message
        : "The server is unreachable.";
    return (
      <div className="flex flex-col gap-3">
        <p className="text-ink">{message}</p>
        <Link href="/browse" className="text-sm font-medium text-coffee underline">
          &larr; Back to catalog
        </Link>
      </div>
    );
  }

  return <ItemDetail item={data} />;
}
