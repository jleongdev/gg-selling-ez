"use client";

import { useMemo, useState } from "react";
import { useCatalog } from "@/hooks/use-catalog";
import { CatalogToolbar } from "@/components/catalog/catalog-toolbar";
import { ItemGrid } from "@/components/catalog/item-grid";
import { isSold } from "@/lib/items";
import { ApiError } from "@/lib/errors";

export default function CatalogPage() {
  const [keyword, setKeyword] = useState("");
  const [status, setStatus] = useState<"all" | "available" | "sold">("all");
  const { data, isPending, isError, error, isFetching } = useCatalog(keyword);

  const filtered = useMemo(() => {
    const items = data ?? [];
    if (status === "all") return items;
    return items.filter((item) => (status === "sold" ? isSold(item) : !isSold(item)));
  }, [data, status]);

  return (
    <div>
      <div className="mb-4 flex items-end justify-between">
        <div>
          <h1 className="text-2xl font-bold text-ink">Browse items</h1>
          <p className="text-sm text-coffee">
            Second-hand listings. Chat with the AI to negotiate a price.
          </p>
        </div>
        {isFetching && !isPending && <span className="text-xs text-coffee">Refreshing…</span>}
      </div>

      <CatalogToolbar
        keyword={keyword}
        onKeywordChange={setKeyword}
        status={status}
        onStatusChange={setStatus}
      />

      {isPending && <div className="border border-tan bg-sand p-10 text-center text-ink">Loading items…</div>}

      {isError && (
        <div className="border border-bark bg-sand p-6 text-center">
          <p className="font-semibold text-ink">Could not load items</p>
          <p className="mt-1 text-sm text-coffee">
            {error instanceof ApiError ? error.message : "The server is unreachable."}
          </p>
        </div>
      )}

      {!isPending && !isError && <ItemGrid items={filtered} />}
    </div>
  );
}
