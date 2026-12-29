# Cloud-Native Microservices CRM

Academic end-to-end project: design, build, containerize, deploy and monitor a CRM.
Full requirements: `docs/SPEC.md`. Progress and decisions: `docs/PROGRESS.md`.

## Workflow
- Read `docs/PROGRESS.md` at the start of every session. Update it after each milestone: what is done, how it was verified, what is next.
- Work one phase at a time. At the end of a phase, run its checks, show the output, and stop for my approval.
- A task is done only when you have run it and seen it work. If you can't run something, say so and give me the exact command.
- Fix root causes. Never weaken, skip or delete a test or health check to make it pass.
- Commit small logical changes. Ask before pushing, publishing images, or deleting clusters, volumes or data.
- Ask before installing system-wide tools.

## Engineering rules
- Keep service names, ports, API contracts and env vars identical across code, Compose, Kubernetes, monitoring and docs.
- Each service owns its data. No service reads another's tables; use its API.
- Never commit secrets. Provide `.env.example` and example Secret manifests.
- Pin dependency and image versions. No `latest` tags.
- Target a laptop with limited resources. Prefer simple over clever.
- Write complete files, with no placeholders or TODO stubs in code.

## Honesty in deliverables
- The report and slides describe only what exists in this repo.
- Never invent test results, metrics, screenshots or deployment evidence. Mark missing items as `[PENDING: how to produce it]`.

## Commands
Add build, test, run and deploy commands here as they are created and verified.
Run from the repository root.

- Install: `uv sync --all-packages` and `npm --prefix frontend ci`
- Backend lint and tests (needs Docker): `./scripts/test-backend.sh`
- Frontend: `npm --prefix frontend run lint`, `npm --prefix frontend test`, `npm --prefix frontend run build`
- Run locally: `uv run python scripts/stack.py`, then `npm --prefix frontend run dev`, then `uv run python scripts/seed.py`
- Docker: `docker compose up --build --wait` (http://localhost:8080), `docker compose run --rm seed`
- Docker exit check, separate project `crm-check`: `./scripts/check-compose.sh`
- Configuration checks: `./scripts/check-config.sh`
- Kubernetes and monitoring: `./scripts/k8s-up.sh`, then `uv run --all-packages python scripts/seed.py http://127.0.0.1:8081`
- Exit checks on the cluster, one at a time: `./scripts/check-k8s.sh`, `./scripts/check-monitoring.sh`, `./scripts/demo-release.sh`
- Release a version: `uv run --all-packages python scripts/release.py deal-service <version>`
- Report: `tectonic report/rapport.tex`
- New migration: in `services/<name>`, with `DATABASE_URL` set, `uv run alembic revision --autogenerate -m "<what>"`
