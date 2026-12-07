# Specs (LeanSpec)

A spec is the contract for one change: the problem, the acceptance criteria, the design and the
tests that prove it. No non-trivial change starts without one (see [`AGENTS.md`](../../AGENTS.md)).

## Rules

- **Under 2,000 tokens.** A spec is read by people reviewing a PR and by agents implementing it;
  both do better with less. Put lasting rationale in an [ADR](../adr/README.md) and lasting
  description in the [living docs](../README.md#living-docs).
- **Start from [`TEMPLATE.md`](TEMPLATE.md).** Frontmatter `id:` must match the filename number,
  and numbers are never reused (`backend/tests/test_spec_registry.py` enforces both).
- **Status** is one of:

  | Status | Meaning |
  |--------|---------|
  | `draft` | Written, not started. |
  | `in-progress` | Being implemented; some acceptance criteria are open. |
  | `complete` | Every acceptance criterion is ticked **and verified against the code**, or explicitly marked *Dropped*, *Deferred* or *Superseded* with the reason. No `- [ ]` remains. |
  | `abandoned` | Not done. Say why in the spec. |
  | `superseded` | Replaced by a later spec; add `superseded_by: SPEC-NNN`. |

- **Specs are records.** Once `complete`, a spec describes what was built at the time. Do not
  edit it to track later changes — write a new spec that references it.

## Workflow

1. Draft the spec (`draft`): context, acceptance criteria, contracts, TDD scenarios, files.
2. Write the failing tests (`in-progress`).
3. Implement until they pass; tick each criterion as it is verified.
4. Set `complete`, then run `mise run docs:index`.

## Index

<!-- vale off -->
<!-- BEGIN GENERATED: do not edit by hand; run `mise run docs:index` -->
| Spec | Title | Status |
|------|-------|--------|
| [SPEC-000](SPEC-000-system-architecture.md) | gg-selling-ez System Architecture and AI Negotiation Engine | complete |
| [SPEC-001](SPEC-001-backend-modular-monolith.md) | Backend Modular Monolith Architecture & Domain Isolation | complete |
| [SPEC-002](SPEC-002-connection-pool-and-ops.md) | Database Connection Pool, Infisical Multi-Folder Secrets & API Domain | complete |
| [SPEC-003](SPEC-003-internationalization-and-human-readable-validation.md) | Full-Stack Trilingual i18n, Server Metadata Sync, and End-to-End Zod Validation | complete |
| [SPEC-004](SPEC-004-admin-otp-email-delivery-and-templates.md) | Admin OTP Email Delivery & Branded HTML Templates | complete |
| [SPEC-005](SPEC-005-trilingual-item-localization.md) | Trilingual Item Localization, Determinate Upload Progress, and Modal Polish | complete |
| [SPEC-006](SPEC-006-notifications-receipts-and-post-purchase-ux.md) | Real-Time SSE Notifications, Purchase Email Receipts & Post-Purchase UX | complete |
| [SPEC-007](SPEC-007-auth-routing-and-logout-redirection.md) | Auth Routing and Context-Aware Logout Redirection | complete |
| [SPEC-008](SPEC-008-admin-item-image-editing.md) | Admin Item Image Editing | complete |
| [SPEC-009](SPEC-009-negotiated-price-and-checkout-handoff.md) | Negotiated Price, Checkout Hand-off and Outcome UX, and Stripe SDK v15 Compatibility | complete |
| [SPEC-010](SPEC-010-chat-notification-fanout-and-handover-indicator.md) | Chat Notification Fan-out, Self-Notification, and Hand-over Indicator | complete |
| [SPEC-011](SPEC-011-multi-worker-notification-fanout.md) | Multi-Worker Notification Fan-out and SSE Concurrency Hardening | complete |
| [SPEC-012](SPEC-012-realtime-chat-hitl-mobile-console-notifications.md) | Real-Time Chat, Human-in-the-Loop, Mobile Console, and Notification Gold Standards | complete |
| [SPEC-013](SPEC-013-modular-email-templates.md) | Modular Email Template Architecture with Jinja2 | complete |
| [SPEC-014](SPEC-014-non-blocking-request-path.md) | Non-Blocking Request Path — Auth Dependency, Storefront and Stripe Webhook | complete |
| [SPEC-015](SPEC-015-build-ci-i18n-security-hardening.md) | Build Cache Optimization, Gold-Standard CI/CD, Full i18n Coverage, and Security Defense | complete |
| [SPEC-016](SPEC-016-storage-cdn-assets.md) | Supabase Storage CDN Assets and FastStart Video Streaming | complete |
| [SPEC-017](SPEC-017-oauth-callback-and-durable-avatar.md) | OAuth callback UX and durable custom avatar | complete |
| [SPEC-018](SPEC-018-oauth-callback-redirect-loop.md) | OAuth callback stranded on the confirming spinner | complete |
| [SPEC-019](SPEC-019-distinct-brand-identity-and-oauth-compliance.md) | Distinct Brand Identity, Vector Overhaul, and Google OAuth Compliance | complete |
| [SPEC-020](SPEC-020-confidential-item-fields.md) | Confidential item fields never leave the server | complete |
| [SPEC-021](SPEC-021-email-notification-design-and-item-name-resolution.md) | Transactional Email Design Overhaul & Item Name Resolution | complete |
| [SPEC-022](SPEC-022-session-expiry-return-redirect.md) | Session-Expiry Return Redirect — Land Back on the Page You Were Kicked Off | complete |
| [SPEC-023](SPEC-023-realtime-discount-sse-and-item-cache.md) | Real-Time Discount SSE Signal and Item Cache | complete |
| [SPEC-024](SPEC-024-cors-headers-on-defense-middleware-rejections.md) | CORS Headers on Defense-Middleware Rejections | complete |
| [SPEC-025](SPEC-025-capacity-hardening-under-concurrent-load.md) | Capacity Hardening Under Concurrent Negotiation Load | complete |
| [SPEC-026](SPEC-026-pre-conference-security-remediation.md) | Pre-Conference Security Remediation | complete |
| [SPEC-027](SPEC-027-console-chat-operability.md) | Console Chat Operability — AI-Status Sync, Filter, Sort, Search | complete |
| [SPEC-028](SPEC-028-human-like-negotiation-and-negotiated-checkout.md) | Human-Like Negotiation Concessions & Negotiated-Price Checkout | complete |
| [SPEC-029](SPEC-029-purchase-receipt-delivery.md) | Purchase-Receipt Email Delivery — Diagnosis & Hardening | complete |
| [SPEC-030](SPEC-030-transactional-email-visual-redesign.md) | Transactional & Auth Email Visual Redesign ("Ledger" System) | complete |
| [SPEC-031](SPEC-031-security-vulnerability-remediation.md) | Security Vulnerability Remediation - CORS Origin Restriction and Agent Tool Authorization Hardening | complete |
| [SPEC-032](SPEC-032-buffered-unread-message-digest.md) | Buffered Unread-Message Digest Email | complete |
| [SPEC-033](SPEC-033-admin-conversation-read-state.md) | Durable Admin Conversation Read State (Mark as Read) | complete |
| [SPEC-034](SPEC-034-image-normalization-and-heif.md) | Server-Side Image Normalization - Auto-Compression and HEIF Ingest | complete |
| [SPEC-035](SPEC-035-cod-and-fcfs-policy.md) | Cash-on-Delivery Refusal and First-Come-First-Served Policy | complete |
| [SPEC-036](SPEC-036-pre-launch-security-remediation.md) | Pre-Launch Security Remediation - CSRF, Fail-Open IDOR, Account Takeover, Payment-Link Spoofing | complete |
| [SPEC-037](SPEC-037-postage-and-shipment-tracking.md) | Postage & Shipment Tracking - Admin Upload, Buyer Notification, Agent Awareness | complete |
| [SPEC-038](SPEC-038-notification-listener-reconnect.md) | Notification Listener Reconnect (Hot-Spin Fix) | complete |
| [SPEC-039](SPEC-039-agent-cost-reduction-and-evaluation.md) | Agent Cost Reduction - Item Knowledge Card over Per-Turn Vision, and a Harness to Prove It | complete |
| [SPEC-040](SPEC-040-detached-chat-turn.md) | Agent Turn Survives the Buyer Closing the Tab | complete |
| [SPEC-041](SPEC-041-buyer-unread-watermark.md) | Buyer Unread State Survives a Reload | complete |
| [SPEC-042](SPEC-042-order-lifecycle-actions.md) | Order Row Actions and the Shipment Modal | complete |
| [SPEC-043](SPEC-043-utc-message-timestamps.md) | Read Watermarks Beat A Server That Isn't On UTC | complete |
| [SPEC-044](SPEC-044-notification-stream-recovery.md) | The Notification Stream Has To Come Back On Its Own | complete |
| [SPEC-045](SPEC-045-broker-membership-race.md) | A Live Stream Attached To A Channel Nobody Publishes To | complete |
| [SPEC-046](SPEC-046-mid-turn-broadcast-duplication.md) | A Broadcast That Lands Mid-Turn Duplicates The Whole Reply | complete |
| [SPEC-047](SPEC-047-mailpit-local-dev-email.md) | Mailpit Local Dev Email + Dev Resend Retirement Plan | complete |
| [SPEC-048](SPEC-048-clear-user-chat-script.md) | Clear User Chat Ops Script | complete |
| [SPEC-049](SPEC-049-edge-proxy-pre-auth-rate-limiting-local-jwt.md) | Pre-Routing ASGI Rate Limiting and Local Cryptographic JWT Verification | complete |
| [SPEC-050](SPEC-050-post-purchase-shipping-flow-fixes.md) | Post-Purchase Shipping Flow Fixes | complete |
| [SPEC-051](SPEC-051-unified-single-agent-architecture.md) | Unified Single-Agent Architecture with Direct Tool Calling | complete |
| [SPEC-052](SPEC-052-agent-automatic-user-language-adaptation.md) | Agent Automatic User Language Adaptation | complete |
| [SPEC-053](SPEC-053-item-store-identity-scoping.md) | Item Store Identity Scoping | complete |
| [SPEC-054](SPEC-054-server-enforced-negotiation-ratchet.md) | Server-Enforced Negotiation Ratchet | complete |
| [SPEC-055](SPEC-055-supabase-user-id-resolution.md) | Supabase User ID Resolution | complete |
| [SPEC-056](SPEC-056-cod-handoff-carries-the-fcfs-caveat.md) | COD Handoff Carries the FCFS Caveat | complete |
| [SPEC-057](SPEC-057-replay-tool-calls-in-agent-history.md) | Replay Tool Calls in Agent History | complete |
| [SPEC-058](SPEC-058-payment-links-must-be-server-issued.md) | Payment Links Must Be Server-Issued | complete |
| [SPEC-059](SPEC-059-checkout-cannot-undercut-the-standing-price.md) | Checkout Cannot Undercut the Standing Price | complete |
| [SPEC-060](SPEC-060-eval-harness-multi-turn-fidelity.md) | Eval Harness Multi-Turn Fidelity | complete |
| [SPEC-061](SPEC-061-modular-monolith-realization.md) | Backend Modular Monolith Realization — Code Relocation & Domain Boundaries | complete |
| [SPEC-062](SPEC-062-server-side-session-httponly-cookies.md) | Server-Side Sessions — httpOnly Cookies for the Buyer App | in-progress |
| [SPEC-063](SPEC-063-realtime-over-the-notification-broker.md) | Realtime Over the Notification Broker, Not a Public Supabase Channel | in-progress |
| [SPEC-064](SPEC-064-boundary-enforcement-covers-the-whole-backend.md) | Boundary Enforcement Covers the Whole Backend | complete |
| [SPEC-065](SPEC-065-migrations-run-in-cicd.md) | Supabase Migrations Run in CI/CD, Not From a Laptop | complete |
| [SPEC-066](SPEC-066-the-domain-graph-is-acyclic.md) | An Actual Modular Monolith — Acyclic Domains, One Composition Root | complete |
| [SPEC-067](SPEC-067-retire-the-conversations-table.md) | Retire the `conversations` Table — Reversibly | complete |
| [SPEC-068](SPEC-068-non-functional-audit-remediation.md) | Non-Functional Audit Remediation | complete |
| [SPEC-069](SPEC-069-dependabot-dependency-updates.md) | Dependabot Owns Dependency Updates | complete |
| [SPEC-070](SPEC-070-security-audit-remediation.md) | Security Audit Remediation | in-progress |
| [SPEC-071](SPEC-071-one-floor-price-resolver.md) | One Floor-Price Resolver, Fail-Closed When the Seller Sets None | complete |
| [SPEC-072](SPEC-072-cloud-prompt-bans-false-floor-claims.md) | The Cloud Prompt Bans False Floor Claims on Every Reply | complete |
| [SPEC-073](SPEC-073-user-media-on-a-first-party-cdn.md) | User Media Is Served from a First-Party CDN and Stored as Keys | in-progress |
| [SPEC-074](SPEC-074-white-box-audit-2026-10-27.md) | Password Changes End Other Sessions, Refunds Replay, Chat Attachments Are Bounded | complete |
| [SPEC-075](SPEC-075-deep-inspection-followups.md) | Re-Sold Items Refund, Dead Sub-Agents Go, Errors Stop Leaking | complete |
| [SPEC-076](SPEC-076-stripe-v1-client-and-generic-error-toasts.md) | StripeClient v1 Checkout Fix & Generic Frontend Error Toasts | complete |
| [SPEC-077](SPEC-077-remove-archived-langchain-community.md) | Remove Archived langchain-community & Refresh LangChain Stack | complete |
| [SPEC-078](SPEC-078-white-box-audit-2026-11-20.md) | White-Box Security Audit Remediation | complete |
| [SPEC-079](SPEC-079-log-hygiene-and-readme-refresh.md) | Production Log Hygiene, Tool Cleanup, and README Refresh | complete |
| [SPEC-080](SPEC-080-migrate-httpx-to-httpx2.md) | Migrate Backend HTTP Client from httpx to httpx2 | complete |
| [SPEC-081](SPEC-081-telegram-webhook-and-seller-onboarding.md) | Telegram Webhook and Seller Onboarding (Day 1) | complete |
| [SPEC-082](SPEC-082-telegram-ai-seller-assistant.md) | Telegram AI Seller Assistant and Automated Listing Creation | complete |
| [SPEC-083](SPEC-083-telegram-listing-management.md) | Telegram Listing Management — Check Status, Edit, Delete | in-progress |
| [SPEC-084](SPEC-084-buy-now-and-seller-qa.md) | Buy Now, Chat Payment Card, and Telegram Seller Q&A | complete |
| [SPEC-085](SPEC-085-signup-confirm-and-buyer-onboarding.md) | Sign-up Confirmation, Buyer Onboarding, and Saved Delivery Details | complete |
| [SPEC-086](SPEC-086-telegram-language-preference.md) | Telegram Multilingual Language Preference | in-progress |
<!-- END GENERATED -->
<!-- vale on -->
