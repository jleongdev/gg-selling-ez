# ADR-0002: Modular Monolith over Distributed gRPC Microservices

- Status: Accepted
- Deciders: Terry (owner), AI Agent
- Superseded in part by: [ADR-0020](0020-code-relocation-into-domain-packages.md), [ADR-0023](0023-the-domain-graph-is-acyclic.md)

## Context

We considered breaking the backend into gRPC microservices as the platform added autonomous negotiations, image analysis, and administration.

The deployment target is a **Vercel Hobby plan FastAPI project** (`backend/` with entrypoint `main:app`).

### Decision Drivers

- **Serverless Bundle and Function Limits:** The Vercel Hobby plan restricts deployment size, function count, and memory.
- **Cold Start Overhead:** Multiple Python microservice deployments increase cold start latency and exceed Hobby plan limits.
- **Browser Compatibility:** Web browsers cannot speak native HTTP/2 gRPC without gRPC-Web proxies such as Envoy.
- **Operational Simplicity:** One modular FastAPI project needs no distributed tracing, service meshes, or multi-service orchestration.
- **Development Velocity:** In-process domain calls avoid network serialization overhead and network failure modes.

## Considered Options

1. **Distributed gRPC Microservices:** Split the backend into separate services (Catalog, Negotiation, Billing, Identity) using protobuf definitions and gRPC channels.
2. **Modular Monolith:** Run one FastAPI application (`main:app`) partitioned into bounded domains (`domains/catalog`, `domains/negotiation`, `domains/billing`, `domains/identity`, `domains/webhooks`) and shared `core/` infrastructure.

## Decision

We chose **Option 2: Modular Monolith**.

- Business logic lives in `backend/domains/` with strict domain boundaries.
- Cross-domain calls use exported service contracts (`CatalogService`, `BillingService`) instead of direct table access.
- Shared infrastructure lives in `backend/core/` (`config.py`, `database.py`, `security.py`, `telemetry.py`).
- One FastAPI project (`backend/main.py`) deploys to the Vercel Hobby plan.

## Consequences

- **Positive:** Low memory footprint (<250 MB RSS), fast tests, zero inter-service network latency, and one Vercel deployment.
- **Negative:** Subdomains cannot scale independently without splitting, which is acceptable for current traffic volumes.
