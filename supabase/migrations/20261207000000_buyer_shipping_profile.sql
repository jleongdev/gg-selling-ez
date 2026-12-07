-- SPEC-085: buyers can save delivery details once, at onboarding.
--
-- The negotiation agent reads them after payment and asks the buyer to confirm
-- instead of asking for every field again. All columns are optional: the
-- onboarding step can be skipped. `onboarded_at` records that the buyer saw the
-- step (saved or skipped), so the app does not keep sending them back to it.
--
-- user_profiles stays service-role only (RLS on, no browser grants).

alter table public.user_profiles
    add column if not exists recipient_name text,
    add column if not exists phone text,
    add column if not exists shipping_address text,
    add column if not exists onboarded_at timestamptz;

notify pgrst, 'reload schema';
