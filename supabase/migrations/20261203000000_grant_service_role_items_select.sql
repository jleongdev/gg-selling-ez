-- Day 1 blocker fix (SPEC-119): the service_role client used by
-- domains/catalog/CatalogService.list_items_by_seller() was denied SELECT on
-- public.items (PostgreSQL 42501 permission denied) because the squashed
-- baseline granted only a column list to anon/authenticated and no direct
-- table privilege to service_role.
-- Authorized by Terry (PM). Dev environment only; do not apply to production
-- without DBA review. RLS remains enabled; this grants no column-level or
-- write privileges.

grant select on public.items to service_role;
