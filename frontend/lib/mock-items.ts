// Mock catalogue for local development.
//
// The seller flow (POST item via the Telegram bot) is not implemented yet, so
// GET /items returns an empty array. The hooks fall back to these records when
// the API has no items — they mimic the real payload exactly (images and
// translations as JSON strings) so the components stay API-shaped.
//
// Remove this module (and the fallbacks in hooks/) once sellers can create items.

import type { Item } from "./types";

export const MOCK_IMAGE = "/meowmeowmeow.jpg";

const translations = (en: string, ms: string, zh: string) =>
  JSON.stringify({ en, ms, zh });

function baseItem(overrides: Partial<Item> & Pick<Item, "id" | "name" | "price">): Item {
  const { id, name, price, ...rest } = overrides;
  return {
    id,
    item_id: id,
    name,
    description: "",
    condition: "good",
    price,
    image_path: null,
    status: "available",
    created_at: "2026-12-01T09:00:00Z",
    translations: null,
    images: null,
    ...rest,
  };
}

export const MOCK_ITEMS: Item[] = [
  baseItem({
    id: "demo-cat-cushion",
    name: "Handmade cat cushion (unused)",
    description:
      "Soft handmade cushion, bought last month and never used. No tears or stains. Cat not included, sorry.",
    condition: "like_new",
    price: 45,
    image_path: MOCK_IMAGE,
    images: JSON.stringify([MOCK_IMAGE]),
    created_at: "2026-12-02T08:30:00Z",
    translations: translations(
      "Handmade cat cushion (unused)",
      "Kusyen kucing buatan tangan (belum digunakan)",
      "手工猫猫靠垫（未使用）",
    ),
    seller_display_name: "Aisyah",
    seller_username: "aisyah_kl",
  }),
  baseItem({
    id: "demo-mechanical-keyboard",
    name: "Mechanical keyboard, brown switches",
    description:
      "87-key TKL board with brown switches. Used for six months, all keys work. Comes with the original USB-C cable.",
    condition: "good",
    price: 180,
    image_path: MOCK_IMAGE,
    images: JSON.stringify([MOCK_IMAGE, MOCK_IMAGE]),
    created_at: "2026-12-01T14:10:00Z",
    translations: translations(
      "Mechanical keyboard, brown switches",
      "Papan kekunci mekanikal, suis coklat",
      "机械键盘，棕色轴",
    ),
    seller_display_name: "Wei Ming",
    seller_username: "weiming_92",
  }),
  baseItem({
    id: "demo-desk-lamp",
    name: "Wooden desk lamp",
    description:
      "Warm-white wooden desk lamp. Small scratch on the base (see photo on request). Bulb included.",
    condition: "fair",
    price: 60,
    image_path: MOCK_IMAGE,
    images: JSON.stringify([MOCK_IMAGE]),
    created_at: "2026-11-28T10:00:00Z",
    translations: translations(
      "Wooden desk lamp",
      "Lampu meja kayu",
      "木质台灯",
    ),
    seller_display_name: "Priya",
  }),
  baseItem({
    id: "demo-yoga-mat-sold",
    name: "Yoga mat 6mm (sold)",
    description: "Non-slip 6mm yoga mat, cleaned after every use. Already sold.",
    condition: "good",
    price: 35,
    status: "sold",
    created_at: "2026-11-20T07:45:00Z",
    translations: translations(
      "Yoga mat 6mm (sold)",
      "Tikar yoga 6mm (terjual)",
      "瑜伽垫 6mm（已售）",
    ),
    seller_display_name: "Hafiz",
  }),
];

export function mockItemsForKeyword(keyword: string): Item[] {
  const needle = keyword.trim().toLowerCase();
  if (!needle) return MOCK_ITEMS;
  return MOCK_ITEMS.filter((item) =>
    `${item.name} ${item.description}`.toLowerCase().includes(needle),
  );
}

export function mockItemById(itemId: string): Item | null {
  return MOCK_ITEMS.find((item) => item.item_id === itemId) ?? null;
}
