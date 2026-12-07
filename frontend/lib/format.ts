// MYR, date, and condition label formatting.

import { INTL_LOCALE, translate, type Locale, type MessageKey } from "./i18n";

export function formatMYR(value: number): string {
  return `RM${value.toFixed(2)}`;
}

export function formatDate(iso: string, locale: Locale = "en"): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleDateString(INTL_LOCALE[locale], { year: "numeric", month: "short", day: "numeric" });
}

const CONDITIONS = new Set(["new", "like_new", "good", "fair", "poor"]);

export function conditionLabel(condition: string, locale: Locale = "en"): string {
  const key = condition?.trim().toLowerCase().replace(/[\s-]+/g, "_");
  return CONDITIONS.has(key) ? translate(locale, `condition.${key}` as MessageKey) : condition || "—";
}
