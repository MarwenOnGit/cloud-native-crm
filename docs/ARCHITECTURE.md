# Architecture

Status: approved 2026-12-29. Requirements source: [`SPEC.md`](SPEC.md).

## 1. Requirements

**Functional**

| Module | Capabilities |
|---|---|
| Customers | Create, view, update, archive; profile and contact information; search and status filter |
| Contacts | Create, view, update, delete; linked to a customer; search |
| Deals | Create, view, update, delete; stage and value; pipeline board |
| Activities | Log and schedule interactions; mark done or cancelled; history per customer |
| Dashboard | Total customers, active deals, pipeline value, pipeline by stage, recent activities |

**Non-functional**

| Quality | Target |
|---|---|
| Independence | Each service has its own image, database, database user and migrations |
| Resilience | A failed service degrades only its own features; every remote call has a timeout |
| Observability | Every backend exposes metrics, liveness, readiness and JSON logs with a request ID |
| Reproducibility | Versions pinned; one command per environment |
| Footprint | Runs on a laptop; no cloud account needed |

**Out of scope:** authentication and user roles, multiple currencies, email sending. Without
authentication the application must not be exposed to an untrusted network.

## 2. Technology choices

| Choice | Why | Alternative rejected |
|---|---|---|
| FastAPI, Python 3.14 | Validation and OpenAPI built in, small memory footprint | Spring Boot: five JVMs on a laptop |
| SQLAlchemy, Alembic | Mature, versioned migrations per service | Raw SQL files: no migration history |
| React, TypeScript, Vite | Typed, fast builds | |
| Recharts | React-native charts, enough for the dashboard | D3: more code for the same charts |
| PostgreSQL | One server, one database and user per service: real isolation, low memory | One server per service |
| kind | Runs in Docker, also runs in GitHub Actions | Minikube: heavier, not needed |
| Traefik | Maintained, supports the standard Ingress resource | ingress-nginx: project retired |
| Plain YAML, Kustomize | Built into kubectl, every object is visible | Helm: templating not needed |
| Prometheus, Grafana | Required by the specification | |
| JSON logs on stdout | Read with `docker compose logs` and `kubectl logs` | Loki: extra memory, not required |

## 3. Components

```mermaid
flowchart LR
  B[Browser] --> I[Traefik Ingress]
  I -- "/" --> F[frontend]
  I -- "/api" --> G[gateway]
  G --> CU[customer-service]
  G --> CO[contact-service]
  G --> D[deal-service]
  G --> A[activity-service]
  CO -. check customer .-> CU
  D -. check customer .-> CU
  A -. check customer .-> CU
  subgraph PG[PostgreSQL server]
    CDB[(customer_db)]
    CODB[(contact_db)]
    DDB[(deal_db)]
    ADB[(activity_db)]
  end
  CU --> CDB
  CO --> CODB
  D --> DDB
  A --> ADB
  P[Prometheus] -. scrape /metrics .-> G & CU & CO & D & A
  GR[Grafana] --> P
```

| Component | Port | Owns | Depends on | When the dependency fails |
|---|---|---|---|---|
| frontend | 8080 | nothing | gateway | Shows an error with a retry button |
| gateway | 8000 | nothing | all services | 503 (unreachable) or 504 (timeout) for that module; dashboard returns the other sections |
| customer-service | 8001 | `customer_db` | PostgreSQL | Not ready, removed from its Service |
| contact-service | 8002 | `contact_db` | PostgreSQL, customer-service | Creating returns 503; everything else works |
| deal-service | 8003 | `deal_db` | PostgreSQL, customer-service | Creating returns 503; everything else works |
| activity-service | 8004 | `activity_db` | PostgreSQL, customer-service | Creating returns 503; everything else works |
| PostgreSQL | 5432 | storage | volume | Services become not ready and recover on their own |

In Docker Compose, a Traefik container named `proxy` plays the role of the Ingress, with the same two
routes. It is the only published port, on `127.0.0.1`. Three networks separate the entry (`edge`), the
`services` and the `data`: the gateway and the frontend cannot reach PostgreSQL.

`libs/common` holds technical plumbing shared by the backends (logging, metrics, health,
database session, customer check). It contains no business rules or tables.

## 4. Communication flows

**Create a deal**

```mermaid
sequenceDiagram
  Browser->>gateway: POST /api/deals
  gateway->>deal-service: POST /deals
  deal-service->>customer-service: GET /customers/{id}
  alt customer exists and is not archived
    customer-service-->>deal-service: 200
    deal-service-->>Browser: 201
  else missing or archived
    deal-service-->>Browser: 422
  else unreachable or slow
    deal-service-->>Browser: 503
  end
```

**Dashboard:** the gateway calls the customer, deal and activity services in parallel. A section whose service failed is
`null` and its name is listed in `unavailable`, so the page still loads.

**Deleting a customer** archives it. Contacts, deals and activities live in other databases, so a
hard delete would need a distributed transaction or leave orphans. An archived customer disappears
from lists, stays readable by ID, and cannot receive new records.

**Request IDs:** the gateway creates `X-Request-ID` (or keeps a valid incoming one) and it is
forwarded on every call and written in every log line.

## 5. What makes this platform different

Most monitoring says "the error rate is 12%". This one says what that means for the business, and
acts on it.

**1. An outage has a price.** deal-service publishes the value of its deals
(`crm_deals_value_tnd`). The gateway counts failed calls to each service
(`crm_upstream_requests_total`), so failures are counted even when the service is gone.
Prometheus combines them:

```
dinars exposed = last known value of open deals x share of deal calls that fail
```

It is an exposure, not a loss: the deals are not gone, sales staff cannot work on them. Alerts are
ordered by this figure.

**2. A bad release cancels itself.** A new version first runs as one canary pod next to the stable
ones. A release script compares the two in Prometheus (error rate, latency), then promotes the
canary or removes it, and writes down why, including the dinars exposed meanwhile. With too little
traffic to judge, it does not promote.

**How it will be proved:** a deliberately faulty version is released on the running cluster, and the
recorded decision goes to `docs/evidence/`.

| Part | Phase | State |
|---|---|---|
| Business and upstream metrics | 2 | Built and tested |
| Canary next to stable | 4 | Planned |
| Exposure query, alert, dashboard, release script, faulty release | 5 | Planned |

## 6. API contracts

Paths below are on the service. Through the gateway they are prefixed with `/api`.
Each service publishes OpenAPI docs at `/docs`.

| Method and path | Result |
|---|---|
| `GET /{resource}` | `{"items": [...], "total": n}`, with `limit` (1-200, default 50) and `offset` |
| `POST /{resource}` | 201 and the object |
| `GET /{resource}/{id}` | 200 or 404 |
| `PATCH /{resource}/{id}` | 200, only the fields sent are changed |
| `DELETE /{resource}/{id}` | 204 |
| `GET /{resource}/stats` | Totals for the dashboard (customers, deals, activities) |
| `GET /api/dashboard` | Gateway only |

| Resource | Fields | List filters |
|---|---|---|
| `customers` | name, email, phone, industry, address, city, country, notes, status (`lead`, `active`, `inactive`), archived_at | `id` (repeatable), `q`, `status`, `include_archived` |
| `contacts` | customer_id, first_name, last_name, email, phone, job_title | `q`, `customer_id` |
| `deals` | customer_id, title, value, stage (`lead`, `qualified`, `proposal`, `negotiation`, `won`, `lost`), expected_close_date | `q`, `customer_id`, `stage` |
| `activities` | customer_id, type (`call`, `email`, `meeting`, `task`, `note`), subject, notes, status (`planned`, `done`, `cancelled`), due_at | `customer_id`, `status`, `type` |

All objects also have `id` (UUID), `created_at` and `updated_at`. `customer_id` cannot be changed
after creation. Errors are `{"detail": ...}`: 404 not found, 422 invalid, 503 or 504 dependency.

Operational endpoints on every backend: `/health/live` (process is up), `/health/ready` (database
reachable; the gateway has no database, so it is ready when it is up), `/metrics`.

## 7. Environment variables

| Variable | Used by | Example |
|---|---|---|
| `DATABASE_URL` | the four services | `postgresql+psycopg://customer:...@postgres:5432/customer_db` |
| `CUSTOMER_SERVICE_URL` | gateway, contact, deal, activity | `http://customer-service:8001` |
| `CONTACT_SERVICE_URL` | gateway | `http://contact-service:8002` |
| `DEAL_SERVICE_URL` | gateway | `http://deal-service:8003` |
| `ACTIVITY_SERVICE_URL` | gateway | `http://activity-service:8004` |
| `HTTP_TIMEOUT_SECONDS` | gateway (default 5), contact, deal, activity (default 2) | `2` |
| `LOG_LEVEL` | all backends | `INFO` |
| `POSTGRES_PASSWORD`, `CUSTOMER_DB_PASSWORD`, `CONTACT_DB_PASSWORD`, `DEAL_DB_PASSWORD`, `ACTIVITY_DB_PASSWORD` | PostgreSQL at first start; Compose also builds each `DATABASE_URL` from them | see `.env.example` |
| `HTTP_PORT`, `VERSION` | Compose only: published port and image tag | `8080`, `0.1.0` |

## 8. Repository

```
frontend/                      React application
gateway/                       API gateway
services/{customer,contact,deal,activity}/
libs/common/                   shared technical code
compose.yaml                   whole application in Docker
docker/                        PostgreSQL and Traefik configuration
k8s/                           Phase 4
monitoring/                    Phase 5
.github/workflows/             Phase 6
tests/                         tests through the gateway
scripts/                       run and test helpers
docs/{diagrams,evidence}/
report/  presentation/         Phase 7
```

## 9. Risks

| Risk | Mitigation |
|---|---|
| Data drifting between services | Archive instead of delete; check the customer through its API |
| Two replicas migrating at once | PostgreSQL advisory lock around migrations |
| HPA has no metrics on kind | Install metrics-server; set CPU requests |
| Commands hitting another local cluster | Dedicated `crm` cluster; explicit `--context kind-crm` |
| Evidence not matching the code | Captured from the running system, stored in `docs/evidence/` |

## 10. Roadmap

Phases and exit checks are in [`SPEC.md`](SPEC.md). Order: architecture, application, Docker,
Kubernetes, monitoring, CI/CD, report and presentation. Each one ends with an approval.
