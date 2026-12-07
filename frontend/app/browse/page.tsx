"use client";

import { useMemo, useState } from "react";
import { AlertCircle, Loader2, Store } from "lucide-react";
import { useCatalog } from "@/hooks/use-catalog";
import { CatalogToolbar } from "@/components/catalog/catalog-toolbar";
import { ItemGrid } from "@/components/catalog/item-grid";
import { isSold } from "@/lib/items";
import { ApiError } from "@/lib/errors";
import { serverMessage, useI18n } from "@/lib/i18n";

export default function CatalogPage() {
  const { locale, t } = useI18n();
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
          <h1 className="flex items-center gap-2 text-2xl font-bold text-ink">
            <Store size={24} aria-hidden="true" />
            {t("browse.title")}
          </h1>
          <p className="text-sm text-coffee">{t("browse.lead")}</p>
        </div>
        {isFetching && !isPending && (
          <span className="flex items-center gap-1 text-xs text-coffee">
            <Loader2 size={14} className="animate-spin" aria-hidden="true" />
            {t("browse.refreshing")}
          </span>
        )}
      </div>

      <CatalogToolbar
        keyword={keyword}
        onKeywordChange={setKeyword}
        status={status}
        onStatusChange={setStatus}
      />

      {isPending && (
        <div className="flex items-center justify-center gap-2 border border-tan bg-sand p-10 text-center text-ink">
          <Loader2 size={18} className="animate-spin" aria-hidden="true" />
          {t("browse.loading")}
        </div>
      )}

      {isError && (
        <div className="border border-bark bg-sand p-6 text-center">
          <p className="flex items-center justify-center gap-2 font-semibold text-ink">
            <AlertCircle size={18} aria-hidden="true" />
            {t("browse.loadError")}
          </p>
          <p className="mt-1 text-sm text-coffee">
            {error instanceof ApiError
              ? serverMessage(locale, error.message, t("browse.loadError"))
              : t("common.serverUnreachable")}
          </p>
        </div>
      )}

      {!isPending && !isError && <ItemGrid items={filtered} />}
    </div>
  );
}
