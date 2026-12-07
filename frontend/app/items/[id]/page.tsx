"use client";

import Link from "next/link";
import { use } from "react";
import {
  AlertCircle,
  ArrowLeft,
  Calendar,
  CheckCircle,
  CreditCard,
  Loader2,
  MessageCircle,
  Tag,
} from "lucide-react";

import ItemGallery from "@/components/item/item-gallery";
import SellerBadge from "@/components/item/seller-badge";
import { useBuyNow } from "@/hooks/use-buy-now";
import { useItem } from "@/hooks/use-item";
import { ApiError } from "@/lib/errors";
import { formatMYR, formatDate, conditionLabel } from "@/lib/format";
import {
  effectivePrice,
  isSold,
  localizedItem,
  parseImages,
} from "@/lib/items";
import type { Item } from "@/lib/types";
import { serverMessage, useI18n } from "@/lib/i18n";

interface ItemDetailProps {
  item: Item;
}

function ItemDetail({ item }: ItemDetailProps) {
  const { locale, t } = useI18n();
  const localized = localizedItem(item, locale);
  const images = parseImages(item);
  const price = effectivePrice(item);
  const discounted =
    item.discounted_price !== undefined &&
    item.discounted_price !== null &&
    item.discounted_price < item.price;
  const sold = isSold(item);
  const { buyNow, pending, error } = useBuyNow(item.item_id ?? item.id, price);

  return (
    <div className="flex flex-col gap-4">
      <Link
        href="/browse"
        className="inline-flex w-fit items-center gap-1 text-sm font-medium text-coffee underline hover:text-ink"
      >
        <ArrowLeft size={15} aria-hidden="true" />
        {t("item.back")}
      </Link>
      <div className="grid gap-8 lg:grid-cols-2">
        <ItemGallery images={images} alt={localized.name} />

        <div className="flex flex-col gap-5">
          <div>
            <h1 className="text-2xl font-bold text-ink">{localized.name}</h1>
            <div className="mt-2 flex flex-wrap gap-2 text-sm text-coffee">
              <span className="inline-flex items-center gap-1 border border-tan bg-sand px-2 py-1">
                <Tag size={14} aria-hidden="true" />
                {conditionLabel(localized.condition, locale)}
              </span>
              <span className="inline-flex items-center gap-1 border border-tan bg-sand px-2 py-1">
                <Calendar size={14} aria-hidden="true" />
                {t("item.listed", { date: formatDate(item.created_at, locale) })}
              </span>
              {sold && (
                <span className="inline-flex items-center gap-1 border border-coffee bg-coffee px-2 py-1 text-cream">
                  <CheckCircle size={14} aria-hidden="true" />
                  {t("item.sold")}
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
              {t("item.description")}
            </h2>
            <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-ink">
              {localized.description || t("item.noDescription")}
            </p>
          </div>

          <SellerBadge item={item} />

          {sold ? (
            <button
              type="button"
              disabled
              className="cursor-not-allowed border border-tan bg-cream px-6 py-3 text-center font-semibold text-coffee"
            >
              {t("item.soldClosed")}
            </button>
          ) : (
            <div className="flex flex-col gap-3">
              <div className="grid gap-3 sm:grid-cols-2">
                <button
                  type="button"
                  onClick={buyNow}
                  disabled={pending}
                  className="btn-primary inline-flex items-center justify-center gap-2 px-6 py-3 text-center font-semibold"
                >
                  {pending ? (
                    <Loader2
                      size={18}
                      className="animate-spin"
                      aria-hidden="true"
                    />
                  ) : (
                    <CreditCard size={18} aria-hidden="true" />
                  )}
                  {pending
                    ? t("item.startingCheckout")
                    : t("item.buyNowPrice", { price: formatMYR(price) })}
                </button>
                <Link
                  href={`/items/${item.item_id ?? item.id}/chat`}
                  className="btn-secondary inline-flex items-center justify-center gap-2 px-6 py-3 text-center font-semibold"
                >
                  <MessageCircle size={18} aria-hidden="true" />
                  {t("item.negotiate")}
                </Link>
              </div>
              {error && (
                <p
                  role="alert"
                  className="flex items-center gap-2 border border-bark bg-sand px-4 py-2 text-sm font-medium text-ink"
                >
                  <AlertCircle
                    size={16}
                    aria-hidden="true"
                    className="shrink-0"
                  />
                  {error}
                </p>
              )}
            </div>
          )}
        </div>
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
  const { locale, t } = useI18n();

  if (isPending) {
    return (
      <p className="flex items-center gap-2 text-ink">
        <Loader2 size={18} className="animate-spin" aria-hidden="true" />
        {t("item.loading")}
      </p>
    );
  }

  if (isError) {
    const message =
      error instanceof ApiError
        ? error.status === 404
          ? t("item.notFound")
          : serverMessage(locale, error.message, t("chat.loadError"))
        : t("common.serverUnreachable");
    return (
      <div className="flex flex-col gap-3">
        <p className="flex items-center gap-2 text-ink">
          <AlertCircle size={18} aria-hidden="true" />
          {message}
        </p>
        <Link
          href="/browse"
          className="inline-flex items-center gap-1 text-sm font-medium text-coffee underline"
        >
          <ArrowLeft size={15} aria-hidden="true" />
          {t("item.back")}
        </Link>
      </div>
    );
  }

  return <ItemDetail item={data} />;
}
