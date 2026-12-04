-- Grant table privileges to service_role (the backend's key).
--
-- RLS bypass is not a GRANT. The initial schema enables RLS on every
-- service-only table but only grants telegram_sellers to service_role.
-- Everywhere else PostgREST answers 42501 "permission denied", beginning with
-- the ban lookup on user_profiles for any authenticated request.
--
-- Supabase's automatic grants only cover objects created by the role that owns
-- those defaults. These tables were created by a different role, so grant
-- explicitly.
--
-- The browser roles keep no access to these tables. They read items through the
-- column-level grant in the initial schema.

revoke all on table public.orders,
    public.transactions,
    public.messages,
    public.chat_settings,
    public.user_profiles,
    public.admin_audit_log,
    public.telegram_sellers
    from anon, authenticated;

grant all on table public.orders,
    public.transactions,
    public.messages,
    public.chat_settings,
    public.user_profiles,
    public.admin_audit_log,
    public.telegram_sellers
    to service_role;

-- items is public-read column-wise, but the backend reads min_price/buyer_id
-- and writes items with the service role.
grant all on table public.items to service_role;

-- messages.id is an identity column; grant sequences so inserts never depend
-- on a default privilege.
grant usage, select on all sequences in schema public to service_role;

-- Keep future objects created by the migration role usable by the backend.
alter default privileges in schema public grant all on tables to service_role;
alter default privileges in schema public grant all on sequences to service_role;

-- PostgREST caches privileges; ask it to reload
notify pgrst, 'reload schema';
