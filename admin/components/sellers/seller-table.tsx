"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { RefreshCw, Search, Store } from "lucide-react";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/errors";
import { formatDate } from "@/lib/format";
import { queryKeys } from "@/lib/query-keys";
import type { AdminSeller } from "@/lib/types";
import { Avatar } from "@/components/shared/avatar";
import { DataTable } from "@/components/shared/data-table";

export function SellerTable() {
  const { data, isPending, isError, error, refetch, isFetching } = useQuery({
    queryKey: queryKeys.sellers,
    queryFn: ({ signal }) => api<AdminSeller[]>("/admin/sellers", { signal }),
  });

  const [search, setSearch] = useState("");

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();
    const list = data ?? [];
    if (!query) return list;
    return list.filter((seller) =>
      [
        seller.display_name,
        seller.username,
        seller.email,
        seller.phone,
        seller.duitnow_id,
        String(seller.telegram_id),
      ].some((value) => String(value ?? "").toLowerCase().includes(query)),
    );
  }, [data, search]);

  return (
    <div>
      <div className="mb-3 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <label className="relative flex-1 sm:max-w-sm">
          <span className="sr-only">Search sellers</span>
          <Search
            size={15}
            aria-hidden="true"
            className="pointer-events-none absolute top-1/2 left-2.5 -translate-y-1/2 text-mocha"
          />
          <input
            className="input-base pl-8"
            placeholder="Search sellers…"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </label>
        <div className="flex items-center gap-2">
          <span className="text-xs text-coffee">
            {filtered.length} of {data?.length ?? 0}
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
          { label: "Seller" },
          { label: "Telegram ID" },
          { label: "Contact" },
          { label: "DuitNow ID" },
          { label: "Joined" },
        ]}
        loading={isPending}
        error={isError ? errorMessage(error, "The server is unreachable.") : null}
        isEmpty={!isPending && !isError && filtered.length === 0}
        emptyMessage={
          (data?.length ?? 0) === 0
            ? "No Telegram sellers have registered yet."
            : "No sellers match this search."
        }
      >
        {filtered.map((seller) => {
          const name =
            seller.display_name || seller.username || `Seller ${seller.telegram_id}`;
          return (
            <tr key={seller.telegram_id}>
              <td>
                <div className="flex items-center gap-2.5">
                  <Avatar name={name} size={32} />
                  <div className="min-w-0">
                    <p className="truncate font-semibold text-ink">{name}</p>
                    {seller.username && (
                      <p className="truncate text-xs text-coffee">@{seller.username.replace(/^@/, "")}</p>
                    )}
                  </div>
                </div>
              </td>
              <td className="font-mono text-xs text-ink">{seller.telegram_id}</td>
              <td className="text-xs text-coffee">
                {seller.phone && <p>{seller.phone}</p>}
                {seller.email && <p className="break-all">{seller.email}</p>}
                {!seller.phone && !seller.email && <span className="text-mocha">—</span>}
              </td>
              <td className="text-xs text-coffee">
                {seller.duitnow_id ? <span className="font-mono">{seller.duitnow_id}</span> : "—"}
              </td>
              <td className="text-xs whitespace-nowrap text-coffee">
                {formatDate(seller.created_at)}
              </td>
            </tr>
          );
        })}
      </DataTable>

      <p className="mt-3 flex items-center gap-1.5 text-xs text-mocha">
        <Store size={13} aria-hidden="true" />
        Sellers register through the Telegram bot. This view is read-only.
      </p>
    </div>
  );
}
