"use client";

import { useEffect, useState } from "react";
import { ListFilter, Search } from "lucide-react";

export function CatalogToolbar({
  keyword,
  onKeywordChange,
  status,
  onStatusChange,
}: {
  keyword: string;
  onKeywordChange: (value: string) => void;
  status: "all" | "available" | "sold";
  onStatusChange: (value: "all" | "available" | "sold") => void;
}) {
  const [draft, setDraft] = useState(keyword);

  useEffect(() => {
    const timer = setTimeout(() => onKeywordChange(draft), 300);
    return () => clearTimeout(timer);
  }, [draft, onKeywordChange]);

  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center">
      <label className="flex-1">
        <span className="mb-1 flex items-center gap-1 text-sm font-semibold text-ink">
          <Search size={15} aria-hidden="true" />
          Search
        </span>
        <input
          className="input-base"
          type="search"
          value={draft}
          placeholder="Search item descriptions"
          onChange={(event) => setDraft(event.target.value)}
        />
      </label>
      <label className="sm:w-44">
        <span className="mb-1 flex items-center gap-1 text-sm font-semibold text-ink">
          <ListFilter size={15} aria-hidden="true" />
          Status
        </span>
        <select
          className="input-base"
          value={status}
          onChange={(event) => onStatusChange(event.target.value as "all" | "available" | "sold")}
        >
          <option value="all">All items</option>
          <option value="available">Available</option>
          <option value="sold">Sold</option>
        </select>
      </label>
    </div>
  );
}
