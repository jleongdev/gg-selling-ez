// Item helpers: parse `images`, resolve localized fields, compute the effective price.

import type { Item, ItemTranslation } from "./types";

export function parseImages(item: Item): string[] {
  const raw = item.images;
  if (raw == null) return [];
  let list: unknown = raw;
  if (typeof raw === "string") {
    try {
      list = JSON.parse(raw);
    } catch {
      return [];
    }
  }
  if (!Array.isArray(list)) return [];
  return list.filter((url): url is string => typeof url === "string" && url.length > 0);
}

export function parseTranslations(item: Item): Record<string, ItemTranslation> {
  const raw = item.translations;
  if (raw == null || raw === "") return {};
  let parsed: unknown = raw;
  if (typeof raw === "string") {
    try {
      parsed = JSON.parse(raw);
    } catch {
      return {};
    }
  }
  if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
    return parsed as Record<string, ItemTranslation>;
  }
  return {};
}

const LOCALES = ["en", "ms", "zh"] as const;

// Pick the localized field with a fallback to the top-level value.
export function localizedItem(item: Item, locale: string): { name: string; description: string; condition: string } {
  const translations = parseTranslations(item);
  const chosen = locale in translations ? translations[locale] : undefined;
  const fallback = LOCALES.map((l) => translations[l]).find((t) => t && (t.name || t.description));
  const t = chosen ?? fallback;
  return {
    name: t?.name?.trim() || item.name,
    description: t?.description?.trim() || item.description,
    condition: t?.condition?.trim() || item.condition,
  };
}

export function effectivePrice(item: Item): number {
  if (item.discounted_price != null && item.discounted_price < item.price) {
    return item.discounted_price;
  }
  return item.price;
}

export function isSold(item: Item): boolean {
  return String(item.status ?? "").trim().toLowerCase() === "sold";
}
