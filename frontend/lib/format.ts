// MYR, date, and condition label formatting.

export function formatMYR(value: number): string {
  return `RM${value.toFixed(2)}`;
}

export function formatDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleDateString("en-MY", { year: "numeric", month: "short", day: "numeric" });
}

const CONDITION_LABELS: Record<string, string> = {
  new: "New",
  like_new: "Like new",
  good: "Good",
  fair: "Fair",
  poor: "Poor",
};

export function conditionLabel(condition: string): string {
  const key = condition?.trim().toLowerCase().replace(/[\s-]+/g, "_");
  return CONDITION_LABELS[key] ?? (condition || "—");
}
