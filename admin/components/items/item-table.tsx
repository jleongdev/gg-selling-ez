"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Lock, Package, RefreshCw, Search } from "lucide-react";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/errors";
import { conditionLabel, formatDate, formatMYR } from "@/lib/format";
import { itemStatus, itemThumbnail } from "@/lib/items";
import { queryKeys } from "@/lib/query-keys";
import type { AdminItem } from "@/lib/types";
import { DataTable } from "@/components/shared/data-table";
import { StatusBadge, type BadgeTone } from "@/components/shared/status-badge";
import { DeleteItemButton } from "./delete-item-button";

function statusTone(status: string): BadgeTone {
  if (status === "available") return "success";
  if (status === "sold") return "neutral";
  return "warning";
}

function Thumb({ src }: { src: string | null }) {
  const [failed, setFailed] = useState(false);
  if (src && !failed) {
    return (
      <img
        src={src}
        alt=""
        onError={() => setFailed(true)}
        className="h-11 w-11 shrink-0 rounded border border-tan object-cover"
      />
    );
  }
  return (
    <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded border border-tan bg-sand text-coffee">
      <Package size={18} aria-hidden="true" />
    </span>
  );
}

export function ItemTable() {
  const { data, isPending, isError, error, refetch, isFetching } = useQuery({
    queryKey: queryKeys.items,
    queryFn: ({ signal }) => api<AdminItem[]>("/admin/items", { signal }),
  });

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");

  const items = useMemo(
    () => [...(data ?? [])].sort((a, b) => (b.created_at || "").localeCompare(a.created_at || "")),
    [data],
  );

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();
    return items.filter((item) => {
      if (statusFilter !== "all" && itemStatus(item) !== statusFilter) return false;
      if (!query) return true;
      return [item.name, item.description, item.seller_telegram_id].some((value) =>
        String(value ?? "").toLowerCase().includes(query),
      );
    });
  }, [items, search, statusFilter]);

  return (
    <div>
      <div className="mb-3 flex flex-col gap-2 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-1 flex-col gap-2 sm:flex-row sm:items-center">
          <label className="relative flex-1 sm:max-w-sm">
            <span className="sr-only">Search items</span>
            <Search
              size={15}
              aria-hidden="true"
              className="pointer-events-none absolute top-1/2 left-2.5 -translate-y-1/2 text-mocha"
            />
            <input
              className="input-base pl-8"
              placeholder="Search items…"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </label>
          <select
            className="select-base sm:w-40"
            aria-label="Filter by item status"
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value)}
          >
            <option value="all">All items</option>
            <option value="available">Available</option>
            <option value="sold">Sold</option>
          </select>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-coffee">
            {filtered.length} of {items.length}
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
          { label: "Item" },
          { label: "Condition" },
          { label: "Price", align: "right" },
          { label: "Floor", align: "right" },
          { label: "Status" },
          { label: "Seller" },
          { label: "Listed" },
          { label: "Actions" },
        ]}
        loading={isPending}
        error={isError ? errorMessage(error, "The server is unreachable.") : null}
        isEmpty={!isPending && !isError && filtered.length === 0}
        emptyMessage={
          items.length === 0 ? "No live items yet." : "No items match these filters."
        }
      >
        {filtered.map((item) => {
          const status = itemStatus(item);
          return (
            <tr key={item.id}>
              <td>
                <div className="flex items-center gap-2.5">
                  <Thumb src={itemThumbnail(item)} />
                  <div className="min-w-0">
                    <p className="max-w-[18rem] truncate font-semibold text-ink">{item.name}</p>
                    <p className="font-mono text-[0.7rem] text-mocha" title={item.id}>
                      {item.id.slice(0, 8)}…
                    </p>
                  </div>
                </div>
              </td>
              <td className="text-xs text-coffee">{conditionLabel(item.condition)}</td>
              <td className="text-right whitespace-nowrap text-ink">
                {item.price == null ? "—" : formatMYR(item.price)}
              </td>
              <td className="text-right whitespace-nowrap">
                <span className="inline-flex items-center gap-1 font-medium text-[#8a5f0a]">
                  <Lock size={11} aria-hidden="true" />
                  {item.min_price == null ? "—" : formatMYR(item.min_price)}
                </span>
              </td>
              <td>
                <StatusBadge tone={statusTone(status)} dot>
                  {status === "available" ? "Available" : status === "sold" ? "Sold" : status}
                </StatusBadge>
              </td>
              <td className="text-xs text-coffee">
                {item.seller_telegram_id != null ? (
                  <span className="font-mono">#{item.seller_telegram_id}</span>
                ) : (
                  "—"
                )}
              </td>
              <td className="text-xs whitespace-nowrap text-coffee">{formatDate(item.created_at)}</td>
              <td>
                <DeleteItemButton itemId={item.id} itemName={item.name} />
              </td>
            </tr>
          );
        })}
      </DataTable>

      <p className="mt-3 flex items-center gap-1.5 text-xs text-mocha">
        <Lock size={13} aria-hidden="true" />
        The floor price (`min_price`) is confidential and visible to admins only. Never share it
        with buyers.
      </p>
    </div>
  );
}
