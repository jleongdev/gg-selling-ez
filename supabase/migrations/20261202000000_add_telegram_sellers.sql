-- Add multi-seller Telegram consignment tables and columns.
-- 1. telegram_sellers (owned by identity)
-- 2. items.seller_telegram_id (owned by catalog)
-- 3. orders.seller_payout_status / seller_paid_at (owned by billing)

CREATE TABLE IF NOT EXISTS public.telegram_sellers (
    telegram_id BIGINT PRIMARY KEY,
    username TEXT,
    display_name TEXT,
    phone TEXT,
    email TEXT,
    duitnow_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE public.telegram_sellers ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.telegram_sellers FROM anon, authenticated;
GRANT ALL ON TABLE public.telegram_sellers TO service_role;

ALTER TABLE public.items
    ADD COLUMN IF NOT EXISTS seller_telegram_id BIGINT REFERENCES public.telegram_sellers(telegram_id);

CREATE INDEX IF NOT EXISTS idx_items_seller_telegram_id
    ON public.items(seller_telegram_id);

GRANT SELECT (seller_telegram_id) ON public.items TO anon, authenticated;

ALTER TABLE public.orders
    ADD COLUMN IF NOT EXISTS seller_payout_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (seller_payout_status IN ('pending', 'paid'));

ALTER TABLE public.orders
    ADD COLUMN IF NOT EXISTS seller_paid_at TIMESTAMPTZ;
