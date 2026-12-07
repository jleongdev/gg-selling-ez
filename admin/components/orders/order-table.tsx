"use client";

import { Fragment, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  ChevronDown,
  ChevronRight,
  ExternalLink,
  RefreshCw,
  Search,
} from "lucide-react";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/errors";
import { formatDate, formatDateTime, formatMYR, orderStatusLabel, shortId } from "@/lib/format";
import { queryKeys } from "@/lib/query-keys";
import type { AdminOrder } from "@/lib/types";
import { DataTable } from "@/components/shared/data-table";
import { StatusBadge, orderStatusTone } from "@/components/shared/status-badge";
import { OrderStatusSelect } from "./order-status-select";
import { PayoutButton } from "./payout-button";
import { RefundButton } from "./refund-button";

const STATUSES = [
  "pending_info",
  "confirmed",
  "shipped",
  "delivered",
  "cancelled",
  "refunded",
] as const;

function safeTrackingUrl(url: string | null): string | null {
  if (!url) return null;
  try {
    const parsed = new URL(url);
    if (parsed.protocol === "http:" || parsed.protocol === "https:") return parsed.toString();
  } catch {
    // Not an absolute URL.
  }
  return null;
}

function Detail({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-[0.65rem] font-bold tracking-wide text-mocha uppercase">{label}</dt>
      <dd className="mt-0.5 text-sm break-words text-ink">{children || "—"}</dd>
    </div>
  );
}

export function OrderTable() {
  const { data, isPending, isError, error, refetch, isFetching } = useQuery({
    queryKey: queryKeys.orders,
    queryFn: ({ signal }) => api<AdminOrder[]>("/admin/orders", { signal }),
  });

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});

  const orders = useMemo(() => {
    const list = [...(data ?? [])];
    return list.sort((a, b) => (b.created_at || "").localeCompare(a.created_at || ""));
  }, [data]);

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();
    return orders.filter((order) => {
      if (statusFilter !== "all" && order.status !== statusFilter) return false;
      if (!query) return true;
      return [
        order.id,
        order.item_name,
        order.buyer_email,
        order.buyer_id,
        order.seller_display_name,
        order.seller_username,
        order.seller_telegram_id,
        order.stripe_payment_id,
        order.recipient_name,
        order.phone,
        order.tracking_number,
      ].some((value) => String(value ?? "").toLowerCase().includes(query));
    });
  }, [orders, search, statusFilter]);

  function toggle(orderId: string) {
    setExpanded((current) => ({ ...current, [orderId]: !current[orderId] }));
  }

  return (
    <div>
      <div className="mb-3 flex flex-col gap-2 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-1 flex-col gap-2 sm:flex-row sm:items-center">
          <label className="relative flex-1 sm:max-w-sm">
            <span className="sr-only">Search orders</span>
            <Search
              size={15}
              aria-hidden="true"
              className="pointer-events-none absolute top-1/2 left-2.5 -translate-y-1/2 text-mocha"
            />
            <input
              className="input-base pl-8"
              placeholder="Search item, buyer, seller, tracking…"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </label>
          <select
            className="select-base sm:w-44"
            aria-label="Filter by status"
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value)}
          >
            <option value="all">All statuses</option>
            {STATUSES.map((status) => (
              <option key={status} value={status}>
                {orderStatusLabel(status)}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center gap-2">
          <span className="text-xs text-coffee">
            {filtered.length} of {orders.length}
          </span>
          <button
            type="button"
            className="btn-secondary btn-sm"
            onClick={() => void refetch()}
            disabled={isFetching}
          >
            <RefreshCw size={13} className={isFetching ? "animate-spin" : ""} aria-hidden="true" />
            Refresh
          </button>
        </div>
      </div>

      <DataTable
        columns={[
          { label: "Order" },
          { label: "Buyer" },
          { label: "Seller" },
          { label: "Amount", align: "right" },
          { label: "Status" },
          { label: "Payout" },
          { label: "Shipment" },
          { label: "Created" },
          { label: "Actions" },
        ]}
        loading={isPending}
        error={isError ? errorMessage(error, "The server is unreachable.") : null}
        isEmpty={!isPending && !isError && filtered.length === 0}
        emptyMessage={
          orders.length === 0 ? "No orders yet." : "No orders match these filters."
        }
      >
        {filtered.map((order) => {
          const isOpen = Boolean(expanded[order.id]);
          const tracking = safeTrackingUrl(order.tracking_url);
          const sellerHandle = order.seller_username ? `@${order.seller_username}` : null;
          const sellerPrimary = order.seller_display_name || sellerHandle || "—";
          const sellerSecondary =
            order.seller_display_name && sellerHandle
              ? sellerHandle
              : order.seller_telegram_id != null
                ? `ID ${order.seller_telegram_id}`
                : null;
          return (
            <Fragment key={order.id}>
              <tr>
                <td>
                  <p className="max-w-[16rem] truncate font-semibold text-ink">
                    {order.item_name || "Untitled item"}
                  </p>
                  <p className="font-mono text-[0.7rem] text-mocha" title={order.id}>
                    {shortId(order.id)}
                  </p>
                </td>
                <td>
                  <p className="max-w-[14rem] truncate text-ink">{order.buyer_email || "—"}</p>
                  {order.buyer_id && (
                    <p className="font-mono text-[0.7rem] text-mocha" title={order.buyer_id}>
                      {shortId(order.buyer_id)}
                    </p>
                  )}
                </td>
                <td>
                  <p className="max-w-[14rem] truncate text-ink">{sellerPrimary}</p>
                  {sellerSecondary && (
                    <p
                      className="text-[0.7rem] text-mocha"
                      title={
                        order.seller_telegram_id != null
                          ? `Telegram ID ${order.seller_telegram_id}`
                          : undefined
                      }
                    >
                      {sellerSecondary}
                    </p>
                  )}
                </td>
                <td className="text-right font-semibold whitespace-nowrap text-ink">
                  {formatMYR(order.amount)}
                </td>
                <td>
                  <StatusBadge tone={orderStatusTone(order.status)} dot>
                    {orderStatusLabel(order.status)}
                  </StatusBadge>
                </td>
                <td>
                  <PayoutButton
                    orderId={order.id}
                    status={String(order.seller_payout_status || "pending")}
                    paidAt={order.seller_paid_at}
                  />
                </td>
                <td className="text-xs text-coffee">
                  {order.courier || order.tracking_number ? (
                    <>
                      <p className="text-ink">{order.courier || "—"}</p>
                      <p className="font-mono break-all">{order.tracking_number || "—"}</p>
                    </>
                  ) : (
                    <span className="text-mocha">Not shipped</span>
                  )}
                </td>
                <td className="text-xs whitespace-nowrap text-coffee">
                  {formatDate(order.created_at)}
                </td>
                <td>
                  <div className="flex flex-wrap items-center gap-1">
                    <OrderStatusSelect orderId={order.id} status={String(order.status)} />
                    <RefundButton itemId={order.item_id} itemName={order.item_name} />
                    <button
                      type="button"
                      onClick={() => toggle(order.id)}
                      aria-label={isOpen ? "Hide order details" : "Show order details"}
                      aria-expanded={isOpen}
                      className="btn-ghost btn-sm px-1.5"
                    >
                      {isOpen ? (
                        <ChevronDown size={15} aria-hidden="true" />
                      ) : (
                        <ChevronRight size={15} aria-hidden="true" />
                      )}
                    </button>
                  </div>
                </td>
              </tr>

              {isOpen && (
                <tr className="bg-sand/25">
                  <td colSpan={9}>
                    <dl className="grid gap-4 px-1 py-2 sm:grid-cols-2 lg:grid-cols-4">
                      <Detail label="Recipient">{order.recipient_name}</Detail>
                      <Detail label="Phone">{order.phone}</Detail>
                      <Detail label="Address">
                        <span className="whitespace-pre-wrap">{order.address}</span>
                      </Detail>
                      <Detail label="Notes">
                        <span className="whitespace-pre-wrap">{order.notes}</span>
                      </Detail>
                      <Detail label="Seller">
                        {order.seller_display_name || sellerHandle ? (
                          <>
                            <span>{order.seller_display_name || sellerHandle}</span>
                            {order.seller_display_name && sellerHandle && (
                              <span className="ml-1 text-coffee">{sellerHandle}</span>
                            )}
                            {order.seller_telegram_id != null && (
                              <span className="ml-1 font-mono text-xs text-mocha">
                                (ID {order.seller_telegram_id})
                              </span>
                            )}
                          </>
                        ) : null}
                      </Detail>
                      <Detail label="Stripe payment">
                        {order.stripe_payment_id ? (
                          <span className="font-mono text-xs">{order.stripe_payment_id}</span>
                        ) : null}
                      </Detail>
                      <Detail label="Shipped">{formatDateTime(order.shipped_at)}</Detail>
                      <Detail label="Delivered">{formatDateTime(order.delivered_at)}</Detail>
                      <Detail label="Tracking">
                        {tracking ? (
                          <a
                            href={tracking}
                            target="_blank"
                            rel="noreferrer noopener"
                            className="inline-flex items-center gap-1 font-semibold text-coffee underline"
                          >
                            Open tracking
                            <ExternalLink size={12} aria-hidden="true" />
                          </a>
                        ) : (
                          order.tracking_number
                        )}
                      </Detail>
                      <Detail label="Item ID">
                        <span className="font-mono text-xs">{order.item_id}</span>
                      </Detail>
                      <Detail label="Payout paid">{formatDateTime(order.seller_paid_at)}</Detail>
                    </dl>
                  </td>
                </tr>
              )}
            </Fragment>
          );
        })}
      </DataTable>
    </div>
  );
}
