// Admin item helpers. The admin item response includes the floor price, so
// this module must never be imported by the buyer app.

import type { AdminItem } from "./types";

export function parseItemImages(item: AdminItem): string[] {
  const raw = item.images;
  let list: unknown = raw;
  if (typeof raw === "string") {
    if (!raw.trim()) return [];
    try {
      list = JSON.parse(raw);
    } catch {
      return [];
    }
  }
  if (!Array.isArray(list)) return [];
  return list.filter((url): url is string => typeof url === "string" && url.length > 0);
}

/** Cover image for tables: first gallery image, else the resolved image_path. */
export function itemThumbnail(item: AdminItem): string | null {
  const [first] = parseItemImages(item);
  return first ?? item.image_path ?? null;
}

export function itemStatus(item: AdminItem): string {
  return String(item.status ?? "available").trim().toLowerCase();
}
