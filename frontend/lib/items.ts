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

// Pick the listing text for a locale. English lives in the top-level columns
// (`translations` holds only ms and zh), so a locale with no translation
// falls back to those columns, never to another language.
export function localizedItem(item: Item, locale: string): { name: string; description: string; condition: string } {
  const translations = parseTranslations(item);
  const t = (LOCALES as readonly string[]).includes(locale) ? translations[locale] : undefined;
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
