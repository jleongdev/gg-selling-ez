# Architecture Decision Records

An ADR records one significant decision: the forces at the time, the options weighed, what was
chosen and what it costs. They follow [Michael Nygard's format](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions)
with the metadata block from [`TEMPLATE.md`](TEMPLATE.md).

## Rules

- **Write one when** a choice is hard to reverse, constrains future work, or a reasonable engineer
  would ask "why did they do it this way?" — a new dependency, a layer boundary, a data-ownership
  rule, an infrastructure move. A feature that follows existing patterns needs a
  [spec](../specs/README.md), not an ADR.
- **ADRs are records, not living docs.** Never rewrite the body of an accepted ADR. When a later
  decision changes it, write a new ADR and set the old one's status to `Superseded by ADR-NNNN`
  (or add `- Superseded in part by:` when only part of it changed).
- **Number sequentially**, `NNNN-kebab-title.md`. The index below is generated from each file's
  metadata block; run `mise run docs:index` after adding one. `backend/tests/test_docs.py` fails
  when it is stale.

## Index

<!-- vale off -->
<!-- BEGIN GENERATED: do not edit by hand; run `mise run docs:index` -->
| ADR | Title | Status |
|-----|-------|--------|
| [0001](0001-payment-concurrency-optimistic-claim.md) | Optimistic claim-at-payment over pessimistic inventory locking | Accepted |
| [0002](0002-modular-monolith-over-grpc-microservices.md) | Modular Monolith over Distributed gRPC Microservices | Accepted |
| [0003](0003-dual-provider-multimodal-llm-failover.md) | Dual-Provider Multimodal LLM Factory with Dynamic Failover | Accepted |
| [0005](0003-infisical-secrets-management-and-api-domain.md) | Multi-Folder Infisical Secrets, Dedicated API Domain, and Google Analytics | Accepted |
| [0006](0006-sentry-session-replay-and-distributed-tracing.md) | Sentry Session Replay and Distributed Tracing Architecture | Accepted |
| [0007](0007-hybrid-edge-cloud-llm-load-balancer.md) | Hybrid Edge-Cloud LLM Load Balancer with Atomic Concurrency Leases | Accepted |
| [0009](0004-confidential-columns-enforced-in-postgres.md) | Seller-Confidential Columns Enforced in Postgres, Not Just in the API | Accepted |
| [0010](0005-cloudflare-r2-media-cdn.md) | Cloudflare R2 for Large Static Media, Not Supabase Storage | Accepted |
| [0011](0006-human-like-negotiation-concessions.md) | Human-Like Negotiation Concessions | Accepted |
| [0012](0007-transactional-email-sender-and-alerting.md) | Transactional Email — Sender Mailbox and Failure Alerting | Accepted |
| [0013](0008-ledger-email-design-system.md) | One "Ledger" Design System for All Transactional and Auth Emails | Accepted |
| [0014](0009-cloudflare-security-posture-hardening.md) | Cloudflare Security Posture Hardening (HSTS, RFC 9116, SPF/DMARC) | Accepted |
| [0015](0010-cors-origin-and-agent-tool-authorization-hardening.md) | CORS Origin and Agent Tool Authorization Hardening | Accepted |
| [0016](0011-buffered-notification-digests.md) | Buffered Notification Digests over Per-Message Email | Accepted |
| [0017](0012-server-side-image-normalization.md) | Server-Side Image Normalization (HEIF Ingest and Auto-Compression) | Accepted |
| [0018](0013-pre-launch-security-remediation.md) | Pre-Launch Security Remediation — Trust Boundaries an Audit Found Open | Accepted |
| [0019](0014-seller-reported-shipment-tracking.md) | Seller-Reported Shipment Tracking | Accepted |
| [0020](0015-item-knowledge-card-over-per-turn-vision.md) | An Item Knowledge Card Instead of Re-Sending the Photos Every Turn | Accepted |
| [0021](0016-agent-turns-outlive-their-http-response.md) | Agent Turns Outlive the HTTP Response That Requested Them | Accepted |
| [0022](0017-a-message-from-the-future-is-history.md) | A Message From the Future Is History, Not News | Accepted |
| [0024](0018-what-a-tool-hands-back-and-when-the-buyer-sees-it.md) | What a Tool Hands Back, and When the Buyer Sees It | Accepted |
| [0025](0025-edge-proxy-pre-auth-rate-limiting-local-jwt.md) | Edge Proxy Lockdown, Pre-Routing ASGI Rate Limiting, and Local Cryptographic JWT Verification | Accepted |
| [0026](0019-unified-single-agent-architecture.md) | Unified Single-Agent Architecture with Direct Tool Calling | Accepted |
| [0027](0020-code-relocation-into-domain-packages.md) | Move the code into the domain packages | Accepted |
| [0028](0021-buyer-sessions-move-behind-the-api.md) | Buyer Sessions Move Behind the API, Not Into an SSR Server | Accepted |
| [0029](0022-ci-owns-production-migrations.md) | CI owns production migrations | Accepted |
| [0030](0023-the-domain-graph-is-acyclic.md) | The domain graph is acyclic | Accepted |
| [0032](0024-origin-authenticated-by-zone-secret-header.md) | The origin authenticates our Cloudflare zone with a secret header | Accepted |
| [0033](0025-user-media-on-a-first-party-cdn.md) | User media is served from R2 on our own domain and stored as keys | Accepted |
<!-- END GENERATED -->
<!-- vale on -->
