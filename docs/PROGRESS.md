# Progress

## Phase 1: Architecture - done (approved 2026-12-29)
- Machine inspected: Ubuntu 26.04, 16 threads, 30 GB RAM; Docker, Compose, kind, kubectl, Node, uv, tectonic and LibreOffice available.
- Design in `docs/ARCHITECTURE.md`.

## Decisions
- 2026-12-30: phases 4 to 7 approved in advance; push each one when its checks pass. Publishing images to a registry is not approved.
- Deadline: Thursday 2026-12-31. Module: Administration système.
- No authentication: not in the specification; listed as a limitation.
- Report in French, on the ENIT template reused from the Big Data project. Code and repository docs in English.
- Subject since 2026-12-30: an e-commerce shop whose clicks guide products and advertising (ARCHITECTURE.md,
  section 5). Priced outages and self-cancelling releases remain, as operations.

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

## Phase 4: Kubernetes - done
Built: `k8s/` (application, Traefik, metrics-server), `scripts/k8s-up.sh`, `docs/KUBERNETES.md`.

Verified on 2026-12-30 with `./scripts/check-k8s.sh` (output in `docs/evidence/phase-4-kubernetes.txt`):
- Every pod ready; application, service names and network rules work.
- Rolling update and rollback: 1,050 requests, none failed. Service pod deleted: 450 requests, none failed.
- PostgreSQL pod deleted: the data is still there.
- 150 requests per second: gateway and deal-service go from 2 to 5 replicas; 5 of 9,000 requests failed.

Problems solved, worth telling at the presentation:
- New pods received nothing: kept-alive connections. One connection per call now.
- Requests failing after exactly 5 seconds while pods changed: connections that never opened. They are
  now given up after 1 second and tried twice more. The lost DNS packet is the likely cause, not a proven one.
- CPU limit of half a core throttled the busiest pods: limit raised to one core.

## Phase 5: Monitoring - done
Built: `monitoring/` (Prometheus, Grafana with two dashboards, exporters, nine alerts, rule tests),
`scripts/release.py`, `demo/releases/`, `docs/MONITORING.md`.

Verified on 2026-12-30 (output in `docs/evidence/phase-5-*.txt` and `docs/evidence/releases/`):
- `./scripts/check-monitoring.sh`: every target up, every panel has data under load, no alert while
  everything works, deal-service stopped is priced at 152,800 TND and alerted, alerts clear after repair.
- `./scripts/demo-release.sh`: 0.2.0 cancelled within 15 seconds, 0.2.1 promoted after 46 seconds.
  The figures change a little from run to run; the decisions did not.

Problems solved:
- `DatabaseDown` fired all the time: `pg_up or vector(0)` kept both sides. The check now also requires silence.
- Grafana ran out of memory at 512 MiB: limit raised to 1 GiB.
- Memory panels counted deleted pods for 5 minutes: `track_timestamps_staleness`.
- Right after a restart of Prometheus, deleted pods still counted as up, so a full outage was priced at
  half its value. Availability now comes from Kubernetes; a rule test reproduces the case.

## Phase 6: CI/CD - done
Built: `.github/workflows/ci-cd.yml`, `scripts/check-config.sh`.

Verified on 2026-12-30, output in `docs/evidence/phase-6-github-actions.txt`:
- `./scripts/check-config.sh` passes locally.
- [First run](https://github.com/MarwenOnGit/cloud-native-crm/actions/runs/52641312572) on GitHub: every
  job passed in under 8 minutes. On a new cluster, 0.2.0 was cancelled after 15 seconds and 0.2.1 promoted.
- The `publish` job is off, so it has never run. To use it, set the repository variable `PUBLISH_IMAGES=true`.

## Phase 7: Report, slides, README - done
Built: `report/rapport.tex` and its PDF (French), `presentation/presentation.pptx` (French, with speaker
notes), `README.md`. The figures come from `docs/evidence/`.

Verified on 2026-12-30: the report compiles and every page was looked at; every slide was rendered with
LibreOffice and looked at. Not opened in PowerPoint itself.

## Shop and marketing - done
Built, frontend only: the shop (`site.html`, `src/site.ts`, `src/products.ts`), the format of a visit
(`src/visits.ts`), the heatmap (`src/heatmap.ts`), the Marketing page (`src/marketing.ts`,
`pages/Marketing.tsx`), and simulated visitors (`scripts/bots.py`).

Verified on 2026-12-30 in Chrome, on a separate Compose project: 25 simulated visits, 25 records in the
CRM; a click in one tab appears on the heatmap of the other in 0.3 s and is not counted twice; no console
error. The Activities page of the CRM shows the heatmap in a frame. 11 frontend tests.
The page of the shop is a marketplace layout made with Tailwind, bundled with its fonts, icons and pictures:
it loads nothing from another website.

The other pages follow the shop: deals are shown as orders, customers have an interest (a category), activities
show the products looked at. An order placed in the shop creates the customer, the order and the activity. The
API is unchanged (words: ARCHITECTURE.md, section 5). `seed.py` adds shop customers and orders; the first
demo data and the leads of the old showcase site were removed from both local environments. The amounts in the
evidence of phases 5 and 6 (152,800 TND) come from that first data.

Known limits: simulated visits only; the 200 latest notes are read; each order creates a new customer;
no consent banner; the search, login, quote and newsletter
fields of the shop are only decoration; its layout is made for a computer screen; clicks may move if the HTML of the shop changes.

## Review of priced outages and releases - done
Found by trying to break them; each was reproduced by a failing test before the fix:
- A cancelled release that contained a migration stopped the current version from restarting. It now
  accepts a newer database (`crm_common/migrations.py`). Replayed with the real images.
- A version with 4 failures in 100 requests was promoted. Promotion now also requires no significant
  difference (`scripts/release.py`).
- With little traffic, one failed call priced every deal. At least 5 per minute are now needed
  (`monitoring/prometheus/rules.yaml`).
- A null character or a huge number in a request answered 500, or dropped the connection. Now 422.
- 0.2.1 of the demonstration sorted each page, not the whole list. The database sorts now.

Verified on 2026-12-30: 75 backend tests, 5 alert rule tests; on the cluster,
`check-k8s.sh`, `check-monitoring.sh` (alert after 21 s) and `demo-release.sh` (0.2.0 cancelled after
15 s, 0.2.1 promoted after 46 s). Phase 5 evidence, report and slides show this run. Phase 4 evidence is
the earlier run, with its 5 failed requests; the new one had none.

## Known limits
- At the start of a sudden peak a few requests fail (5 of 9,000) until new pods are ready.
- One node and one PostgreSQL: either one stopping stops everything.
- No authentication: do not expose the application to a public network.
- Alerts are shown in Grafana and Prometheus, not sent to anyone.


## Grafana centred on the visitors - done
The first dashboard opens on the live heatmap of the shop and the number of users on it. The panels and the alert
in dinars left Grafana; the calculation stays in Prometheus, for `release.py` and `check-monitoring.sh`.

Verified on 2026-12-31 on the cluster, in Chrome: two pages of the shop opened then closed, 0, 2, then 0 users; a
click appears on the heatmap within a second; deal-service stopped, only `ServiceUnavailable` is shown in Grafana.
76 backend tests. The screenshots of the first dashboard, the report and slides 10 to 12 follow this change.
`grafana-release.png` is the earlier capture: only its last row, which has not changed, is used.
