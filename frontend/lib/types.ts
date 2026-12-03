// Shared API types for the buyer storefront.

export interface ItemTranslation {
  name?: string;
  description?: string;
  condition?: string;
}

export interface Item {
  id: string;
  item_id: string; // alias of id, emitted by the API
  name: string;
  description: string;
  condition: string;
  price: number;
  image_path: string | null;
  status: "available" | "sold" | string;
  created_at: string;
  translations: Record<string, ItemTranslation> | string | null;
  images?: string | string[] | null; // JSON string of CDN URLs
  discounted_price?: number | null; // buyer-private; only when signed in
  seller_telegram_id?: string | number | null;
  seller_display_name?: string | null;
  seller_username?: string | null;
  seller_phone?: string | null;
}

export interface SessionUser {
  id: string;
  email?: string;
  user_metadata?: Record<string, unknown>;
}
