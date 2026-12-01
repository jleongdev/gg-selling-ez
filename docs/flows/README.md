# Core Product Flows

`gg-selling-ez` removes manual work for both sellers and buyers.

---

## 1. Seller Listing Flow (Telegram Bot)

1. The seller starts a chat with the Telegram bot (`/start`).
2. FastAPI (`POST /webhooks/telegram`) verifies `X-Telegram-Bot-Api-Secret-Token` and registers the seller via `SellerService.upsert_telegram_seller`.
3. The bot asks for an optional phone number (for buyer inquiries) and optional email (for fallback sale alerts).
4. The seller uploads 1 to 4 item photos.
5. The backend runs `image_analyzer` (`ilmu-vision-v1.3`) to generate a 3-language draft (English, Bahasa Melayu, Chinese) with title, description, condition, listing price, and floor price.
6. After seller approval, `CatalogService.create_item_for_seller` uploads images to Cloudflare R2 and publishes the item to the storefront.
7. The bot replies with the live storefront URL (`{FRONTEND_URL}/items/{item_id}`).
8. Returning sellers can create, view status, edit, or delete their listings directly in Telegram.

---

## 2. Buyer Negotiation and Checkout Flow (Storefront)

1. The buyer browses items on the React/Next.js storefront (`/` and `/items/[id]`).
2. The buyer opens the AI negotiation chat and sends an offer.
3. The ILMU AI agent (`ilmu-v3.1`) calls `evaluate_offer` on the server to check the hidden `min_price` and negotiation ratchet.
4. Replies stream to the browser over SSE (`EventSource` with `withCredentials: true`).
5. When the buyer accepts a price, the agent calls `create_checkout_link` and returns a server-issued Stripe Checkout URL.
6. The buyer pays on Stripe Checkout (Carousell-style escrow).

---

## 3. Order Fulfillment and Consignment Payout Flow

1. Stripe calls `POST /payment/webhook/stripe` (or the storefront calls `/payment/confirm-payment` on `/checkout/success`).
2. `fulfill_purchase` atomically claims the item as `sold` (`CatalogService.claim_item_as_sold`) and creates one idempotent order.
3. Billing emits `purchase.fulfilled` on `core/bus.py` with `item_id`, `order_id`, `amount`, `item_name`, and `seller_telegram_id`.
4. Subscribers post the confirmation in buyer chat, notify the seller on Telegram, and send email alerts (Resend in prod, Mailpit in dev).
5. After handoff, the admin marks the seller payout as paid in the Admin Console (`PATCH /admin/orders/{order_id}/payout`).
