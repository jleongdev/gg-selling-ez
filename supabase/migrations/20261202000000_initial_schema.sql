-- Initial schema for gg-selling-ez (multi-seller Telegram consignment marketplace).
-- Clean squashed baseline for a fresh Supabase Postgres database.

create extension if not exists "pgcrypto";

-- ============================================================
-- telegram_sellers (owned by identity; service_role only)
-- ============================================================
create table if not exists public.telegram_sellers (
    telegram_id  bigint primary key,
    username     text,
    display_name text,
    phone        text,
    email        text,
    duitnow_id   text,
    created_at   timestamptz not null default now(),
    updated_at   timestamptz not null default now()
);

alter table public.telegram_sellers enable row level security;
revoke all on table public.telegram_sellers from anon, authenticated;
grant all on table public.telegram_sellers to service_role;

-- ============================================================
-- items (owned by catalog; anon/authenticated read non-confidential columns)
-- ============================================================
create table if not exists public.items (
    id                 uuid primary key default gen_random_uuid(),
    name               text not null,
    description        text,
    condition          text,
    price              numeric,
    min_price          numeric,
    image_path         text,
    status             text not null default 'available',
    buyer_id           uuid,
    seller_telegram_id bigint references public.telegram_sellers(telegram_id),
    translations       jsonb,
    deleted_at         timestamptz,
    created_at         timestamptz not null default now(),
    updated_at         timestamptz not null default now()
);

create index if not exists items_status_idx on public.items (status);
create index if not exists idx_items_seller_telegram_id on public.items (seller_telegram_id);

create or replace function public.items_touch_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
    new.updated_at := now();
    return new;
end;
$$;

drop trigger if exists items_touch_updated_at on public.items;
create trigger items_touch_updated_at
    before update on public.items
    for each row execute function public.items_touch_updated_at();

alter table public.items enable row level security;

revoke select on public.items from anon, authenticated;
grant select (
    id,
    name,
    description,
    condition,
    price,
    image_path,
    status,
    created_at,
    translations,
    seller_telegram_id,
    deleted_at,
    updated_at
) on public.items to anon, authenticated;

drop policy if exists "Public can read items" on public.items;
create policy "Public can read items"
    on public.items
    for select
    to anon, authenticated
    using (deleted_at is null);

-- ============================================================
-- orders (owned by billing; service_role only)
-- ============================================================
create table if not exists public.orders (
    id                   uuid primary key default gen_random_uuid(),
    item_id              uuid references public.items(id) on delete cascade,
    item_name            text,
    buyer_id             uuid,
    amount               numeric,
    status               text not null default 'pending_info',
    stripe_payment_id    text unique,
    recipient_name       text,
    phone                text,
    address              text,
    notes                text,
    courier              text,
    tracking_number      text,
    tracking_url         text,
    shipped_at           timestamptz,
    delivered_at         timestamptz,
    seller_payout_status text not null default 'pending'
        check (seller_payout_status in ('pending', 'paid')),
    seller_paid_at       timestamptz,
    created_at           timestamptz not null default now(),
    updated_at           timestamptz not null default now()
);

create index if not exists orders_buyer_id_idx on public.orders (buyer_id);
create index if not exists orders_item_id_idx on public.orders (item_id);
create index if not exists orders_shipped_at_idx on public.orders (shipped_at desc) where shipped_at is not null;

alter table public.orders enable row level security;

-- ============================================================
-- transactions (owned by billing; service_role only)
-- ============================================================
create table if not exists public.transactions (
    id                uuid primary key default gen_random_uuid(),
    item_id           uuid references public.items(id) on delete set null,
    buyer_email       text,
    amount            numeric,
    stripe_payment_id text unique,
    status            text not null default 'completed',
    created_at        timestamptz not null default now()
);

alter table public.transactions enable row level security;

-- ============================================================
-- messages (owned by negotiation; append-only, service_role only)
-- ============================================================
create table if not exists public.messages (
    id         bigint generated always as identity primary key,
    user_id    uuid not null,
    item_id    uuid references public.items(id) on delete set null,
    role       text not null,
    content    text not null,
    source     text not null default 'ai',
    tool_calls jsonb,
    created_at timestamptz not null default now()
);

create index if not exists messages_user_id_id_idx on public.messages (user_id, id desc);
alter table public.messages enable row level security;

-- ============================================================
-- chat_settings (owned by negotiation; service_role only)
-- ============================================================
create table if not exists public.chat_settings (
    user_id           uuid primary key,
    ai_enabled        boolean not null default true,
    admin_intervening boolean not null default false,
    user_last_read_at timestamptz,
    updated_at        timestamptz not null default now()
);

alter table public.chat_settings enable row level security;

-- ============================================================
-- user_profiles (owned by identity; service_role only)
-- ============================================================
create table if not exists public.user_profiles (
    id           uuid primary key,
    display_name text,
    avatar_url   text,
    is_banned    boolean not null default false,
    updated_at   timestamptz not null default now()
);

alter table public.user_profiles enable row level security;

-- ============================================================
-- admin_audit_log (owned by identity; service_role only)
-- ============================================================
create table if not exists public.admin_audit_log (
    id            uuid primary key default gen_random_uuid(),
    actor_user_id uuid,
    actor_email   text,
    action        text not null,
    target        text,
    ip            text,
    created_at    timestamptz not null default now()
);

create index if not exists admin_audit_log_created_at_idx on public.admin_audit_log (created_at desc);
alter table public.admin_audit_log enable row level security;

-- ============================================================
-- admin_chat_inbox() RPC (read-only conversation summary; service_role only)
-- ============================================================
create or replace function public.admin_chat_inbox()
returns table (
    user_id        uuid,
    message_count  bigint,
    last_content   text,
    last_role      text,
    last_source    text,
    last_activity  timestamptz,
    last_human_at  timestamptz
)
language sql
stable
security invoker
set search_path = public
as $$
    select distinct on (m.user_id)
        m.user_id,
        count(*) over w,
        left(m.content, 100),
        m.role,
        m.source,
        max(m.created_at) over w,
        max(m.created_at) filter (where m.role = 'human') over w
    from public.messages m
    window w as (partition by m.user_id)
    order by m.user_id, m.id desc;
$$;

revoke all on function public.admin_chat_inbox() from public;
do $$
begin
    if exists (select 1 from pg_roles where rolname = 'anon') then
        execute 'revoke all on function public.admin_chat_inbox() from anon';
    end if;
    if exists (select 1 from pg_roles where rolname = 'authenticated') then
        execute 'revoke all on function public.admin_chat_inbox() from authenticated';
    end if;
    if exists (select 1 from pg_roles where rolname = 'service_role') then
        execute 'grant execute on function public.admin_chat_inbox() to service_role';
    end if;
end
$$;
