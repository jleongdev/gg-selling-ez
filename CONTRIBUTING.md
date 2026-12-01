# Contributing

`gg-selling-ez` is a team hackathon project licensed under the [MIT License](LICENSE).
Read [AGENTS.md](AGENTS.md) before you change code or documentation.

## Setup

Run the one-command setup script for your OS:

```bash
# macOS
chmod +x scripts/setup.sh && ./scripts/setup.sh

# Windows (PowerShell)
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

Then run `mise run dev` to start the local stack.
See [Getting Started](docs/tutorials/getting-started.md) for details.

## Making a Change

1. **Follow your PRD:** Check your workstream in `docs/prd/`.
2. **Respect domain boundaries:** Domains import strictly downward (`identity < catalog < billing < negotiation`). Run `uv run pytest tests/test_domain_boundaries.py`.
3. **Update OpenAPI:** Run `mise run docs:openapi` after you change FastAPI routes.
4. **Write docs in ASD-STE100:** Keep sentences short, active, and exact.
5. **Run local checks:** Run `mise run lint` and `mise run test:backend` before you push.

## Commit Messages

Use [Conventional Commits](https://www.conventionalcommits.org/) with a scope:
- `feat(api): add telegram seller webhook`
- `feat(web): connect storefront catalog`
- `fix(billing): handle payout status`
- `docs: update deployment guide`

## Reporting Bugs and Security Issues

- **Bugs and features:** Open a [GitHub issue](https://github.com/terryong31/gg-selling-ez/issues/new/choose).
- **Security bugs:** Follow [SECURITY.md](SECURITY.md). Do not open a public issue.

## Conduct

Follow [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
