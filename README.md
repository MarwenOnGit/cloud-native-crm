# Cloud-Native CRM

A CRM built as microservices: React frontend, FastAPI services, PostgreSQL, Docker, Kubernetes,
Prometheus, Grafana and GitHub Actions. Academic project.

Two things make it different:

- **An outage has a price.** When deals are affected, monitoring says how many dinars of open deals
  cannot be worked on, not only how many requests fail.
- **A bad release cancels itself.** A new version first gets part of the real traffic. If it does
  worse than the current one, it is removed, and the decision is recorded.

![A stopped service, priced in Grafana](docs/evidence/screenshots/grafana-outage.png)

| Read | For |
|---|---|
| [Architecture](docs/ARCHITECTURE.md) | Services, API contracts, variables, decisions |
| [Kubernetes](docs/KUBERNETES.md) | Deploy, inspect, demonstrate, troubleshoot, remove |
| [Monitoring and releases](docs/MONITORING.md) | Figures, alerts, investigating a failure, the release rules |
| [Report](report/rapport.pdf) and [slides](presentation/presentation.pptx) | In French |
| [Evidence](docs/evidence/) | Output of every check, screenshots, release decisions |
| [Progress](docs/PROGRESS.md) | What is done, how it was verified, known limits |

There is no authentication: do not expose the application to an untrusted network.

## Run it with Docker

You need Docker with Compose. Run everything from the repository root.

```bash
cp .env.example .env                    # then change every password
docker compose up --build --wait        # http://localhost:8080
docker compose run --rm seed            # optional demo data
```

The same frontend serves a showcase website at `/site.html`. It measures the visit in the browser:
the campaign (`?utm_campaign=facebook`), the seconds spent on each section and the clicks. The contact
form sends them to the CRM as a new customer and an activity. `/site.html?heatmap` draws the clicks on
the website: at once for a visit in another tab of the same browser, from the CRM for the others. Simulated visitors, which add test leads:

```bash
uv run --all-packages --with playwright==1.66.1 python scripts/bots.py http://127.0.0.1:8080 10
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

## Run it on Kubernetes, with monitoring

You need Docker, [kind](https://kind.sigs.k8s.io), kubectl and uv. The script creates a local cluster
called `crm` and does not touch your other clusters.

```bash
./scripts/k8s-up.sh
uv run --all-packages python scripts/seed.py http://127.0.0.1:8081   # optional demo data
```

Application on http://localhost:8081, Grafana on http://localhost:3000, Prometheus on
http://localhost:9090.

```bash
kubectl --context kind-crm -n crm scale deployment deal-service --replicas 0   # an outage, in dinars
kubectl --context kind-crm -n crm scale deployment deal-service --replicas 2   # repair it
./scripts/demo-release.sh                                                      # a bad release, then a good one
kind delete cluster --name crm                                                 # remove everything
```

## Test it

```bash
./scripts/test-backend.sh               # lint, unit and integration tests, on real PostgreSQL
npm --prefix frontend run lint
npm --prefix frontend test
npm --prefix frontend run build
./scripts/check-config.sh               # scripts, Dockerfiles, workflow, manifests, alert rules
./scripts/smoke-test.sh                 # the running application on port 8080
```

The tests need ports 8000 to 8004 free, so stop `stack.py` first.

Whole environments, each in a few minutes:

```bash
./scripts/check-compose.sh              # Docker, from a clean state, in a separate project
./scripts/check-k8s.sh                  # scaling, updates, recovery, network rules
./scripts/check-monitoring.sh           # targets, dashboards, a priced outage and its repair
```

## CI/CD

[`.github/workflows/ci-cd.yml`](.github/workflows/ci-cd.yml) runs on every push to `main` and every
pull request.

- **Continuous integration** answers "is this commit good?": the tests above, in parallel.
- **Continuous delivery** answers "can it be put into service?": the commit is deployed to a temporary
  Kubernetes cluster and tested there, and the faulty release must cancel itself.
- *Continuous deployment* would then put it into production without a person deciding. There is no
  production here, so it stops before that.

Publishing the images to `ghcr.io` is off. To turn it on, set the repository variable
`PUBLISH_IMAGES` to `true`.

## Build the report

`tectonic report/rapport.tex` writes `report/rapport.pdf`.
