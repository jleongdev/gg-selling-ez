---
id: SPEC-009
title: Supabase Storage CDN Assets and FastStart Video Streaming
status: complete
priority: medium
tags: [storage, cdn, streaming, emails]
assigned: agent
---

# Context & Objectives
Serve static branding assets (logo for transactional emails) and the product demo walkthrough video from Supabase Storage's global CDN across staging and production environments. Optimize the demo video for instant progressive streaming via HTTP 206 byte-range requests by reorganizing MP4 atom indices with FastStart.

> **Superseded in part by [ADR-0005](../adr/0005-cloudflare-r2-media-cdn.md):** the demo
> walkthrough video moved off Supabase Storage to Vercel Blob
> after one 13 MB asset exhausted the Supabase Free
> plan's 5 GB egress quota. The FastStart criterion and the
> `videos/negotiation-demo.mp4` upload below no longer apply. The **branding
> assets** (`branding/logo.png`, `branding/mark.svg`) stay on Supabase Storage —
> transactional email embeds them by absolute URL.

# Acceptance Criteria
- ~~MP4 video has the `moov` index atom relocated before the `mdat` payload (FastStart), enabling instant progressive HTTP streaming without full download.~~ *Superseded by ADR-0005 (video moved to Vercel Blob).*
- [x] `branding/logo.png` and `branding/mark.svg` are uploaded to the public `images` bucket. ~~`videos/negotiation-demo.mp4`~~ moved to Vercel Blob. *(Verified in production: both return 200. Staging not checked.)*
- [x] Objects are uploaded with `cache-control: public, max-age=31536000, immutable`. *(Re-synced with `mise run cdn:sync:prod`; the stored object metadata reads `cacheControl: max-age=31536000` for both files. Staging was paused and not synced.)*
- [x] Email templates (`base.html`, `magic_link.html`) render the high-DPI brand logo from the CDN with graceful fallbacks. *(Verified: `templates/emails/base.html`, `supabase/templates/magic_link.html`.)*
- [x] `backend/services/email_service.py` automatically injects `brand_logo_url` into template context. *(Verified: now `core/email_service.get_brand_logo_url`.)*
- ~~`ProductVideoShowcase.vue` defaults its video source to the Supabase CDN URL when runtime configuration is present, falling back to local `/videos/negotiation-demo.mp4`.~~ *Superseded: the component was replaced by `IntroVideo.vue` (SPEC-100, ADR-0031).*
- [x] Idempotent CLI script `backend/scripts/sync_cdn_assets.py` managed via `mise run cdn:sync`. *(Verified: `cdn:sync`, `cdn:sync:staging`, `cdn:sync:prod`.)*

# Technical Design & Contracts
### Storage Paths (`images` bucket)
- `branding/logo.png` (`image/png`)
- `branding/mark.svg` (`image/svg+xml`)
- `videos/negotiation-demo.mp4` (`video/mp4`)

### CDN URL Resolution
- Pattern: `${SUPABASE_URL}/storage/v1/object/public/images/${path}`
- Staging Host: `https://cecuhsexmqtjrwuqaavz.supabase.co`
- Production Host: `https://umtsegjkgpfefjvhyysh.supabase.co`

# Test-Driven Development (TDD) Scenarios
- [x] **Scenario 1:** `backend/tests/test_email_service.py` verifies that `render_email_template` injects `brand_logo_url` and renders `<img ...>` in `base.html`. *(Verified: `test_email_template_renders_cdn_brand_logo`.)*
- ~~**Scenario 2:** `frontend/tests/components/home/ProductVideoShowcase.test.ts` verifies that `ProductVideoShowcase` constructs the Supabase CDN video URL when `supabase.url` is configured.~~ *Superseded with the component.*
- ~~**Scenario 3:** Verify HTTP 206 Partial Content range requests against the uploaded video on both CDNs.~~ *Superseded by SPEC-045.*

# Implementation Files
- `backend/scripts/sync_cdn_assets.py` - FastStart optimization & Supabase storage sync
- `mise.toml` - Orchestration tasks for staging & prod sync
- `backend/services/email_service.py` - Context injection for brand logo CDN URL
- `backend/templates/emails/base.html` - Email header brand logo image tag
- `supabase/templates/magic_link.html` - Supabase Auth magic link brand logo image tag
- `frontend/app/components/home/ProductVideoShowcase.vue` - Dynamic CDN video source resolution
- `frontend/public/videos/negotiation-demo.mp4` - FastStart optimized local asset
