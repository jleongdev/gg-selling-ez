# ADR-0025: User media is served from Vercel Blob and stored as keys

- Status: Accepted

## Context

ADR-0021 made FastAPI the BFF: the frontend makes no Supabase calls.
That held for API traffic and uploads, but every item photo and avatar still pointed to the Supabase Storage host because rows stored `get_public_url()` output.
`img-src https:` let it through until SPEC-107 surfaced it when a service-worker rule re-issued those loads as `fetch()` under `connect-src`.

Those images must stay publicly fetchable: link-preview bots read `og:image`, the LLM provider fetches photos for vision, and mail clients load the logo without carrying our cookie.

## Considered options

1. **Proxy bytes through FastAPI** (`api.gg-selling-ez.app/media/…`) — strictest reading of "everything through the API", but every image byte crosses the FastAPI backend and still pays Supabase egress.
2. **A Vercel rewrite fronting Supabase Storage** — hides the vendor host without moving anything; Supabase egress is still billed and adds proxy overhead.
3. **Vercel Blob via `MEDIA_CDN_URL`** — the Vercel Blob store already exists (ADR-0005); offloads Supabase egress; served from the same Vercel Edge Network as the frontend. Chosen.

## Decision

- Uploads stay server-side (re-encoded per ADR-0012) and go to Vercel Blob through `core/cdn.py`, the only module that talks to object storage.
- Rows store object keys. `media_url()` builds the URL at read time from `MEDIA_CDN_URL`, so a future host change is configuration, not a data migration.
- Every object name is unique and written `immutable`; a replaced photo is a new key.
- Legacy Supabase URLs are read as keys, so the deploy does not wait on the row rewrite.
- After prod is verified, `img-src` and `media-src` are narrowed to first-party hosts, the Vercel Blob host, and the Google avatar host.

## Consequences

- The browser no longer contacts Supabase for anything.
  Media egress stops counting against Supabase quotas and cannot throttle auth or the database (ADR-0005's blast-radius argument, now for user media).
- `BLOB_READ_WRITE_TOKEN` joins Infisical, and `core/cdn.py` uploads directly via the Vercel Blob API.
- If `MEDIA_CDN_URL` uses a custom subdomain (`cdn.gg-selling-ez.app`), `.gg-selling-ez.app` cookies are sent to it.
  That is acceptable because it serves only raster images re-encoded under `nosniff`.
- Two stores exist until the copy is verified; the Supabase bucket is retired in phase 2.
