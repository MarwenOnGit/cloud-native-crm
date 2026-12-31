# Architecture

Status: approved 2026-12-29. Requirements source: [`SPEC.md`](SPEC.md).

## 1. Requirements

**Functional**

| Module | Capabilities |
|---|---|
| Customers | Create, view, update, archive; profile and contact information; search and status filter |
| Contacts | Create, view, update, delete; linked to a customer; search |
| Orders (`deals` in the API) | Create, view, update, delete; status and value; board. An order placed in the shop appears here |
| Activities | Log and schedule interactions; mark done or cancelled; history per customer |
| Dashboard | Total customers, open orders and their value, orders by status, recent activities |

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

On Kubernetes, every stateless component runs at least two replicas. The gateway and deal-service grow
to five when their CPU use passes 70% of what they request. PostgreSQL is a single StatefulSet pod:
Kubernetes restarts it, but the application waits meanwhile. Network policies refuse every connection
that is not in the diagram. Commands and object list: [`KUBERNETES.md`](KUBERNETES.md).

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

**Every call opens a new connection.** Kubernetes shares connections between pods, not requests: a
reused connection would send everything to the same pod, and a new or canary pod would receive
nothing. The connection gets 1 second and two more tries, because a lost DNS packet otherwise costs
5 seconds. Retrying is safe there, since nothing has been sent yet. The cost is a DNS lookup per call,
acceptable at this scale.

## 5. What makes this platform different

### From clicks to decisions

The shop (`frontend/site.html`, `src/site.ts`) has no backend of its own. It keeps the cart and the visit
in the browser, then writes one activity through the existing API: with the order, or under the customer
"Anonymous visitors" when the visitor leaves without buying. `src/visits.ts` defines the format of its
notes. The Marketing page (`src/marketing.ts`) and the heatmap (`src/heatmap.ts`) read them back.

| | Sells well for its clicks | Sells little |
|---|---|---|
| **At least the average clicks** | Advertise it | Review its price or description |
| **Fewer** | Make it more visible | Do not promote |

No suggestion below 50 clicks in total. The page reads the 200 latest notes.

An order also creates a customer and a deal. The API keeps the general words of a CRM, and the screens show
those of a shop (`src/format.ts`, `src/resources.tsx`):

| API | Screen |
|---|---|
| `deals`: `title`, `value`, `expected_close_date` | Orders: products, total, delivery |
| `stage`: `lead`, `qualified`, `proposal`, `negotiation`, `won`, `lost` | New, confirmed, preparing, shipped, delivered, cancelled |
| customer `industry`; `status` `lead`, `active` | Interest (a category of the shop); new, buyer |
| contact `job_title` | Role |

### Operations

Most monitoring says "the error rate is 12%". This one says what that means for the business, and
acts on it.

**1. An outage has a price.** deal-service publishes the value of its deals
(`crm_deals_value_tnd`). The gateway counts failed calls to each service
(`crm_upstream_requests_total`), so failures are counted even when the service is gone.
Prometheus combines them:

```
dinars exposed = last known value of open deals x share of deal calls that fail
```

It is an exposure, not a loss: the deals are not gone, sales staff cannot work on them. Above
5,000 TND for 15 seconds, the `DealsExposed` alert fires, with the amount in its text.

**2. A bad release cancels itself.** A new version first runs as one canary pod next to the stable
ones. A release script compares the two in Prometheus (error rate, latency), then promotes the
canary or removes it, and writes down why, including the dinars exposed meanwhile. With too little
traffic to judge, or a doubt that remains, it does not promote.

**Proof:** `scripts/check-monitoring.sh` stops deal-service and checks the price, the alert and the
repair. `scripts/demo-release.sh` releases a deliberately faulty version, then its correction. Their
output and the recorded decisions are in [`evidence/`](evidence/). How it works in detail, and its
limits: [`MONITORING.md`](MONITORING.md).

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
| `POST /api/presence` | 204, gateway only: a page of the shop is open |

| Resource | Fields | List filters |
|---|---|---|
| `customers` | name, email, phone, industry, address, city, country, notes, status (`lead`, `active`, `inactive`), archived_at | `id` (repeatable), `q`, `status`, `include_archived` |
| `contacts` | customer_id, first_name, last_name, email, phone, job_title | `q`, `customer_id` |
| `deals` | customer_id, title, value, stage (`lead`, `qualified`, `proposal`, `negotiation`, `won`, `lost`), expected_close_date | `q`, `customer_id`, `stage` |
| `activities` | customer_id, type (`call`, `email`, `meeting`, `task`, `note`), subject, notes, status (`planned`, `done`, `cancelled`), due_at | `customer_id`, `status`, `type` |

All objects also have `id` (UUID), `created_at` and `updated_at`. `customer_id` cannot be changed
after creation. Errors are `{"detail": ...}`: 404 not found, 422 invalid, 503 or 504 dependency.

Operational endpoints on every backend: `/health/live` (process is up, running version), `/health/ready` (database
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
| `MONITORING_DB_PASSWORD` | PostgreSQL at first start, optional: creates the read-only `monitoring` user | set by `k8s-up.sh` |
| `APP_VERSION` | all backends, set when the image is built | `0.1.0` |
| `HTTP_PORT`, `VERSION` | Compose only: published port and image tag | `8080`, `0.1.0` |

## 8. Repository

```
frontend/                      React application
gateway/                       API gateway
services/{customer,contact,deal,activity}/
libs/common/                   shared technical code
compose.yaml                   whole application in Docker
docker/                        PostgreSQL and Traefik configuration
k8s/                           cluster, application, Ingress controller, metrics-server
monitoring/                    Prometheus, Grafana, exporters, rules and dashboards
demo/releases/                 the faulty version and its correction
.github/workflows/             CI/CD
tests/                         tests through the gateway
scripts/                       run, deploy, release and check
docs/diagrams/                 diagrams of the report (TikZ)
docs/evidence/                 output of the checks, screenshots, release decisions
report/  presentation/         French report (LaTeX) and slides (PowerPoint)
```

## 9. Risks

| Risk | Mitigation |
|---|---|
| Data drifting between services | Archive instead of delete; check the customer through its API |
| Two replicas migrating at once | PostgreSQL advisory lock around migrations |
| A cancelled release leaves its migration behind | The previous version accepts a newer database when it starts |
| HPA has no metrics on kind | Install metrics-server; set CPU requests |
| Commands hitting another local cluster | Dedicated `crm` cluster; explicit `--context kind-crm` |
| Evidence not matching the code | Captured from the running system, stored in `docs/evidence/` |

## 10. Roadmap

Phases and exit checks are in [`SPEC.md`](SPEC.md). Order: architecture, application, Docker,
Kubernetes, monitoring, CI/CD, report and presentation. Each one ends with an approval.
