-- SPEC-084: per-seller Telegram language preference.
-- Additive, nullable column: NULL means the seller has not chosen a
-- language yet (the bot prompts on /start). Proposed for Terry's approval;
-- do not apply to production without review.

alter table public.telegram_sellers
    add column if not exists preferred_language text;

-- Restrict values to the supported languages (en / zh / ms), NULL allowed.
do $$
begin
    if not exists (
        select 1 from pg_constraint where conname = 'telegram_sellers_language_check'
    ) then
        alter table public.telegram_sellers
            add constraint telegram_sellers_language_check
            check (preferred_language in ('en', 'zh', 'ms'));
    end if;
end $$;
