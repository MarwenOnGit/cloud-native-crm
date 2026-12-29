# Cloud-Native CRM

A CRM built as microservices: React frontend, FastAPI services, PostgreSQL and Docker. Kubernetes,
Prometheus and Grafana follow in later phases. Academic project, built phase by phase; see
[progress](docs/PROGRESS.md) for what exists today.

- [Architecture](docs/ARCHITECTURE.md)
- [Specification](docs/SPEC.md)

There is no authentication: do not expose the application to an untrusted network.

## Run it with Docker

You need Docker with Compose. Run everything from the repository root.

```bash
cp .env.example .env                    # then change every password
docker compose up --build --wait        # http://localhost:8080
docker compose run --rm seed            # optional demo data
```

| Task | Command |
|---|---|
| State of the containers | `docker compose ps` |
| Follow one service | `docker compose logs -f deal-service` |
| Follow one request everywhere | `docker compose logs --no-log-prefix \| grep <X-Request-ID>` |
| Stop, keep the data | `docker compose down` |
| Stop and **delete the data** | `docker compose down --volumes` |

| Problem | Cause and fix |
|---|---|
| `Copy .env.example to .env first` | The passwords are missing: do the first step above |
| `password authentication failed` | `.env` changed after the volume was created. PostgreSQL only reads it once: restore the old passwords, or delete the data |
| `port is already allocated` | Change `HTTP_PORT` in `.env` |

## Run it for development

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
./scripts/check-compose.sh              # Docker, from a clean state, in a separate project
./scripts/smoke-test.sh                 # the running application on port 8080
```

The tests need ports 8000 to 8004 free, so stop `stack.py` first.
