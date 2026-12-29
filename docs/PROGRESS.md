# Progress

## Phase 1: Architecture - done (approved 2026-12-29)
- Machine inspected: Ubuntu 26.04, 16 threads, 30 GB RAM; Docker, Compose, kind, kubectl, Node, uv, tectonic and LibreOffice available.
- Design in `docs/ARCHITECTURE.md`.

## Decisions
- 2026-12-30: phases 4 to 7 approved in advance; push each one when its checks pass. Publishing images to a registry is not approved.
- Deadline: Thursday 2026-12-31. Module: Administration système.
- No authentication: not in the specification; listed as a limitation.
- Report in French, on the ENIT template reused from the Big Data project. Code and repository docs in English.
- Distinctive feature: outages priced in dinars, and releases that cancel themselves (ARCHITECTURE.md, section 5).

## Phase 2: Application - done (approved 2026-12-29)
Built: four services with migrations, gateway, frontend, demo data, local runner.

Verified on 2026-12-29:
- `./scripts/test-backend.sh`: lint clean, 56 tests pass on real PostgreSQL. Six of them run through
  the gateway against running services, including one that stops customer-service.
- Frontend: lint and build clean, 5 tests pass.
- Headless Chrome on the running stack: created a customer, contact, deal and activity, moved the
  deal, archived the customer; dashboard shows the seeded data; no console errors. This was a manual
  check, not an automated test in the repository.

Known limits:
- The frontend bundle is 721 kB (213 kB gzipped), above Vite's 500 kB warning.
- Archiving a customer keeps its open deals in the pipeline figures.

## Phase 3: Docker - done (approved 2026-12-30)
Built: one Dockerfile per component, `compose.yaml` with three networks and health checks, a Traefik
entry point, one PostgreSQL user per database, demo data, smoke test and exit check.

Verified on 2026-12-30 with `./scripts/check-compose.sh` (output in `docs/evidence/phase-3-compose.txt`):
- From a clean state, all 8 containers become healthy.
- Smoke test passes: frontend, and the tests through the gateway (the one that stops a local process
  is skipped there; the script stops the container instead).
- Data survives recreating every container; services recover after a service or database restart.
- A service user cannot open another service's database.
- About 416 MiB of memory for the whole application, idle.
- In headless Chrome on port 8080: dashboard charts and pipeline load, no console errors.

## Next: Phase 4, Kubernetes
