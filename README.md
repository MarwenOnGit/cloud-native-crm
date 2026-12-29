# Cloud-Native CRM

A CRM built as microservices: React frontend, FastAPI services and PostgreSQL. Docker, Kubernetes,
Prometheus and Grafana follow in later phases. Academic project, built phase by phase; see
[progress](docs/PROGRESS.md) for what exists today.

- [Architecture](docs/ARCHITECTURE.md)
- [Specification](docs/SPEC.md)

There is no authentication: do not expose the application to an untrusted network.

## Run it locally

You need Docker, [uv](https://docs.astral.sh/uv/) and Node.js 24. Run everything from the
repository root.

```bash
uv sync --all-packages
npm --prefix frontend ci
uv run python scripts/stack.py          # terminal 1: database, services and gateway
npm --prefix frontend run dev           # terminal 2: http://localhost:5173
uv run python scripts/seed.py           # terminal 3: optional demo data
```

Stopping `stack.py` with Ctrl+C deletes its database. API docs: <http://127.0.0.1:8001/docs>
(customers), and ports 8002 (contacts), 8003 (deals) and 8004 (activities).

## Test it

```bash
./scripts/test-backend.sh               # lint, unit and integration tests, on real PostgreSQL
npm --prefix frontend run lint
npm --prefix frontend test
npm --prefix frontend run build
```

The tests need ports 8000 to 8004 free, so stop `stack.py` first.
