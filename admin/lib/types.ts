// API response types for the admin console.
// Mirrors the FastAPI contracts in backend/console and backend/domains/*/admin_*.
// Never copy the admin item type into the buyer app: it carries `min_price`.

export interface AdminSession {
  valid: boolean;
  email: string;
}

export interface AdminSummary {
  users: number;
  sellers_total: number;
  conversations: number;
  items_total: number;
  items_available: number;
  items_sold: number;
  orders_total: number;
  orders_pending: number;
  orders_confirmed: number;
  orders_shipped: number;
  orders_delivered: number;
  payouts_pending: number;
  payouts_paid: number;
  sales_total: number;
}

export type OrderStatus =
  | "pending_info"
  | "confirmed"
  | "shipped"
  | "delivered"
  | "cancelled"
  | "refunded";

export type PayoutStatus = "pending" | "paid";

export interface AdminOrder {
  id: string;
  item_id: string | null;
  item_name: string | null;
  buyer_id: string | null;
  buyer_email: string | null;
  seller_telegram_id: number | null;
  seller_username: string | null;
  seller_display_name: string | null;
  amount: number | null;
  status: OrderStatus | string;
  stripe_payment_id: string | null;
  recipient_name: string | null;
  phone: string | null;
  address: string | null;
  notes: string | null;
  courier: string | null;
  tracking_number: string | null;
  tracking_url: string | null;
  shipped_at: string | null;
  delivered_at: string | null;
  seller_payout_status: PayoutStatus | string;
  seller_paid_at: string | null;
  created_at: string;
  updated_at: string | null;
}

export interface AdminSeller {
  telegram_id: number;
  username: string | null;
  display_name: string | null;
  phone: string | null;
  email: string | null;
  duitnow_id: string | null;
  created_at: string;
  updated_at: string | null;
}

export interface AdminUser {
  id: string;
  email: string | null;
  display_name: string;
  avatar_url: string | null;
  is_banned: boolean;
  ai_enabled: boolean;
  created_at: string | null;
}

export interface AdminItem {
  id: string;
  name: string;
  description: string | null;
  condition: string | null;
  price: number | null;
  min_price: number | null;
  image_path: string | null;
  images: string | string[] | null;
  status: string;
  translations: Record<string, unknown> | string | null;
  seller_telegram_id: number | null;
  created_at: string;
  updated_at: string | null;
}

export interface ChatSummary {
  user_id: string;
  display_name: string;
  avatar_url: string | null;
  email: string | null;
  created_at: string | null;
  is_banned: boolean;
  message_count: number;
  last_message: string;
  last_role: string;
  ai_enabled: boolean;
  last_activity: string | null;
}

export interface ChatMessage {
  role: string;
  content: string;
  source: string;
}

export interface ChatTranscript {
  user_id: string;
  messages: ChatMessage[];
}

export interface AiStatus {
  user_id: string;
  ai_enabled: boolean;
}
