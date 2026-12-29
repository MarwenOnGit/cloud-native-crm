# Operating the application on Kubernetes

Run every command from the repository root. The cluster is called `crm`; every command names it with
`--context kind-crm`, so another cluster on the same machine is never touched. To type less:

```bash
alias k='kubectl --context kind-crm -n crm'
```

## Deploy

Needs Docker, [kind](https://kind.sigs.k8s.io), kubectl and uv.

```bash
./scripts/k8s-up.sh                                              # create or update everything
uv run --all-packages python scripts/seed.py http://127.0.0.1:8081   # optional demo data
```

| Address | What |
|---|---|
| http://localhost:8081 | Application |
| http://localhost:3000 | Grafana (read-only without login) |
| http://localhost:9090 | Prometheus |

The script builds the images, copies them into the cluster, creates random passwords the first time,
applies the manifests and waits until every pod is ready. Running it again updates what changed.

## What is in `k8s/`

| Object | Where | Why |
|---|---|---|
| Deployment, Service | `app/*-service.yaml`, `gateway.yaml`, `frontend.yaml` | 2 replicas each; an update starts a new pod before it stops an old one |
| Init container `migrate` | the four services | Applies database migrations; a lock makes replicas wait for each other |
| StatefulSet, PersistentVolumeClaim | `app/postgres.yaml` | The data outlives the pod |
| HorizontalPodAutoscaler | `gateway.yaml`, `deal-service.yaml` | 2 to 5 replicas, at 70% of the requested CPU |
| ConfigMap | `app/kustomization.yaml` | Addresses and timeouts; its name contains a hash, so a change restarts the pods |
| Secret | created by the script, model in `secrets.example.yaml` | One password per service |
| Ingress | `app/ingress.yaml`, served by `traefik/` | `/api` to the gateway, the rest to the frontend |
| NetworkPolicy | `app/network-policies.yaml` | Everything is refused unless allowed; only the services reach PostgreSQL |
| Pod Security `restricted` | `namespace.yaml` | The cluster refuses pods running as root |

## Inspect

```bash
k get pods -o wide                       # state of the pods
k get deployments,hpa,ingress,pvc
k top pods                               # CPU and memory
k logs -f deploy/deal-service            # one pod of the service
k logs -l app=deal-service --prefix      # all of them
k describe pod <name>                    # events at the end explain most problems
k exec -it postgres-0 -- psql -U postgres -c '\l'
```

## Demonstrate

```bash
k scale deployment contact-service --replicas 4          # scaling
k get endpointslices -l kubernetes.io/service-name=contact-service   # service discovery
k delete pod -l app=customer-service                     # recovery
k rollout history deployment/deal-service                # versions
k rollout undo deployment/deal-service                   # back to the previous one
uv run --all-packages python scripts/load.py --rps 150 --seconds 60  # autoscaling, watch: k get hpa -w
./scripts/demo-release.sh                                # a bad release cancels itself
```

`./scripts/check-k8s.sh` does most of this in about four minutes and checks the results. Its last output is in
[`evidence/phase-4-kubernetes.txt`](evidence/phase-4-kubernetes.txt).

## Troubleshoot

| Symptom | Likely cause | What to do |
|---|---|---|
| `ImagePullBackOff` on a `crm/` image | The image is not in the cluster | Run `./scripts/k8s-up.sh` again |
| `Init:Error` or `Init:CrashLoopBackOff` | The migration cannot reach the database | `k logs <pod> -c migrate`, then `k get pod postgres-0` |
| Pod running but not `READY` | `/health/ready` fails: no database | `k describe pod <pod>`; it becomes ready again on its own |
| `password authentication failed` | A Secret was recreated, but PostgreSQL keeps its first password | Restore the Secret, or delete the cluster |
| 503 from `/api/...` | No ready pod behind that service | `k get pods -l app=<service>` |
| `TARGETS: <unknown>` in `k get hpa` | metrics-server is not ready yet | Wait a minute, then `kubectl --context kind-crm -n kube-system logs deploy/metrics-server` |
| `port is already allocated` when creating the cluster | 8081, 9090 or 3000 is used | Free it, or change `hostPort` in `k8s/kind.yaml` |

## Remove

```bash
kubectl --context kind-crm delete namespace crm   # the application AND ITS DATA
kind delete cluster --name crm                    # everything
```
