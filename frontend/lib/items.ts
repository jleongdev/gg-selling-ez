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

// Older generated descriptions open with "Product Name: … / Category: … /
// Description:" (or its Malay and Chinese form). The title and category show
// elsewhere, so hide that header. Mirrors backend core/listing_text.py, which
// strips it from new listings.
// Regex patterns that match generated text; never displayed.
const FIELD_LABELS =
  // i18n-ignore: regex pattern
  "product name|item name|product title|name|title|category|categories|brand name|nama produk|nama barang|nama|tajuk|kategori|产品名称|商品名称|名称|标题|类别|分类|商品类别|产品类别";
const INTRO_LABELS =
  // i18n-ignore: regex pattern
  "description|product description|item description|penerangan|keterangan|deskripsi|描述|商品描述|产品描述";
const DECOR = "[#>*_\\-\\s]*";
const FIELD_LINE = new RegExp(`^${DECOR}(?:${FIELD_LABELS})${DECOR}\\s*[:：].*$`, "i");
const INTRO_LINE = new RegExp(`^${DECOR}(?:${INTRO_LABELS})[*_\\s]*(?:[:：]${DECOR}(.*))?$`, "i");

export function stripListingHeader(text: string): string {
  if (!text) return text;
  const lines = text.replace(/\r\n/g, "\n").split("\n");
  let index = 0;
  let stripped = false;
  while (index < lines.length) {
    const line = lines[index].trim();
    if (!line) {
      index += 1;
      continue;
    }
    if (FIELD_LINE.test(line)) {
      stripped = true;
      index += 1;
      continue;
    }
    const intro = INTRO_LINE.exec(line);
    if (intro) {
      stripped = true;
      const rest = (intro[1] ?? "").trim();
      if (rest) {
        lines[index] = rest;
        break;
      }
      index += 1;
    }
    break;
  }
  return stripped ? lines.slice(index).join("\n").trim() : text;
}

// Pick the listing text for a locale. English lives in the top-level columns
// (`translations` holds only ms and zh), so a locale with no translation
// falls back to those columns, never to another language.
export function localizedItem(item: Item, locale: string): { name: string; description: string; condition: string } {
  const translations = parseTranslations(item);
  const t = (LOCALES as readonly string[]).includes(locale) ? translations[locale] : undefined;
  return {
    name: t?.name?.trim() || item.name,
    description: stripListingHeader(t?.description?.trim() || item.description),
    condition: t?.condition?.trim() || item.condition,
  };
}

export function effectivePrice(item: Item): number {
  if (item.discounted_price != null && item.discounted_price > 0 && item.discounted_price < item.price) {
    return item.discounted_price;
  }
  return item.price;
}

export function savingsForPrice(publicPrice: number, currentPrice: number) {
  const publicSen = Math.round(publicPrice * 100);
  const savedSen = publicSen - Math.round(currentPrice * 100);
  return currentPrice > 0 && savedSen > 0 ? { amount: savedSen / 100, fraction: savedSen / publicSen } : null;
}

export function isSold(item: Item): boolean {
  return String(item.status ?? "").trim().toLowerCase() === "sold";
}
