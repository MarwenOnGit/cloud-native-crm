# Progress

## Phase 1: Architecture - done (approved 2026-12-29)
- Machine inspected: Ubuntu 26.04, 16 threads, 30 GB RAM; Docker, Compose, kind, kubectl, Node, uv, tectonic and LibreOffice available.
- Design in `docs/ARCHITECTURE.md`.

## Decisions
- No authentication: not in the specification; listed as a limitation.
- Documents in English until told otherwise.

## Open questions
- Deadline.
- Report language, ENIT template, names on the title page.

## Phase 2: Application - done, waiting for approval
Built: four services with migrations, gateway, frontend, demo data, local runner.

Verified on 2026-12-29:
- `./scripts/test-backend.sh`: lint clean, 53 tests pass on real PostgreSQL. Six of them run through
  the gateway against running services, including one that stops customer-service.
- Frontend: lint and build clean, 5 tests pass.
- Headless Chrome on the running stack: created a customer, contact, deal and activity, moved the
  deal, archived the customer; dashboard shows the seeded data; no console errors. This was a manual
  check, not an automated test in the repository.

Known limits:
- The frontend bundle is 721 kB (213 kB gzipped), above Vite's 500 kB warning.
- Archiving a customer keeps its open deals in the pipeline figures.

## Next: Phase 3, Docker
