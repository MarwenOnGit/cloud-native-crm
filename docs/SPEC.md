# Specification: Cloud-Native Microservices CRM

## Goal
A real, reproducible, locally runnable CRM that demonstrates the full microservices lifecycle for an academic engineering project.

## Stack
Defaults below. In Phase 1, confirm or challenge each with a short justification.
- Frontend: React + TypeScript, responsive, with charts
- Backend: Python FastAPI (Java Spring Boot is the alternative)
- Database: PostgreSQL, one database or schema and one user per service
- Containers: Docker, Docker Compose
- Orchestration: kind or Minikube
- Monitoring: Prometheus, Grafana
- CI/CD: GitHub Actions

## Functional requirements
- Customers: create, view, update, delete; profile and contact information; search and filtering
- Contacts: manage contacts and link them to customers
- Deals: manage opportunities with status and value; pipeline view
- Activities: log interactions, schedule activities, view history
- Dashboard: total customers, active deals, pipeline statistics, recent activities, charts and KPIs

## Architecture
Independently deployable Customer, Contact, Deal and Activity services, an API gateway, a frontend and PostgreSQL. No monolithic backend.
For each service define responsibilities, endpoints, data ownership, dependencies and behaviour when a dependency fails.
REST between services, with validation, error handling, timeouts and OpenAPI docs.

## Phases and exit checks
Each phase ends when its checks pass and I approve.

### 1. Architecture and planning (no application code)
Deliver `docs/ARCHITECTURE.md`: requirements (functional and non-functional), stack justification, Mermaid diagram, communication flows, data ownership, API contracts, ports, env vars, repository tree, risks and roadmap.
Check: I approve it.

### 2. Application
Backend services, database migrations, gateway, frontend. Unit tests, API integration tests, basic frontend tests.
Check: all tests pass; create/read/update/delete works through the gateway for every module; the dashboard shows real data.

### 3. Docker
A Dockerfile per component, Compose file with internal network, env vars, persistent volumes and health checks. Seed data for demos.
Check: from a clean state, `docker compose up --build` reaches all-healthy; a smoke test script passes; data survives a restart.

### 4. Kubernetes
Manifests for Deployments, ClusterIP Services, Ingress, ConfigMaps, Secrets, PVCs, liveness and readiness probes, resource requests and limits, and HPA where practical.
Check: all pods Ready; app reachable through Ingress; demonstrate service discovery, scaling, a rolling update and recovery after deleting a pod. Save command output to `docs/evidence/`. Document deploy, inspect, troubleshoot and remove.

### 5. Monitoring and observability
Application metrics, Prometheus config, provisioned Grafana with dashboard JSON, and alert rules.
Dashboards: availability, requests per second, response time, error rate, CPU and memory, database metrics.
Check: all Prometheus targets up; panels show data under generated load; stopping a service fires an alert. Document how to investigate it, and explain monitoring vs logging vs observability.

### 6. CI/CD
GitHub Actions: checkout, install, lint and quality checks, tests, image builds, publish to a registry when configured, and a realistic deployment step. Explain CI vs CD.
Check: the workflow is valid and its steps pass locally. A real GitHub run counts as evidence only after it has happened.

### 7. Report, presentation and README
- README: setup, deployment, monitoring, troubleshooting.
- LaTeX report in `report/`, compiling to PDF: title page, contents, lists of figures and tables, introduction and objectives, requirements, technology choices, architecture, services, implementation, Docker, Kubernetes, monitoring, CI/CD, testing, challenges, results, limitations and improvements, conclusion, bibliography. Include diagrams, code excerpts and real evidence.
- PowerPoint in `presentation/`, 12 to 15 slides: title, problem, objectives, stack, architecture, services, demo, Docker, Kubernetes, Prometheus, Grafana, CI/CD, testing and results, lessons learned, conclusion and future work. Consistent cloud-native visual style, diagrams over text.
- Screenshots of the app and Grafana: capture them from the running system (e.g. with Playwright). Ask me for any you can't capture.
Check: LaTeX compiles; slides render without overflow; every claim matches the repo.

## Repository layout
Separate folders for frontend, each service, gateway, Kubernetes, monitoring, CI workflows, tests, docs, diagrams, report and presentation.
