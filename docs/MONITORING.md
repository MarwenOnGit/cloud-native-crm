# Monitoring and releases

## Three different things

| | Question | Here |
|---|---|---|
| **Monitoring** | Is something wrong? | Prometheus compares known figures with thresholds and raises alerts |
| **Logging** | What happened exactly? | Each backend writes one JSON line per request on stdout, with a request ID |
| **Observability** | Why is it wrong, even if nobody foresaw it? | A property of the system, not a tool: metrics, logs and the shared request ID together let you go from "deals are failing" to the line that failed |

## Where the figures come from

| Source | Gives |
|---|---|
| Each backend, `/metrics` | Requests, errors, response times, running version |
| deal-service | `crm_deals_value_tnd`: value of the deals by stage |
| gateway | `crm_upstream_requests_total`: calls to each service, failed or not, counted by the caller |
| gateway | `crm_shop_heartbeats_total`: one signal every 5 seconds from each open page of the shop. Calls per second x 5 = users now, up to 30 seconds late |
| kubelet | CPU and memory of every container |
| kube-state-metrics | Available replicas, restarts, autoscalers |
| postgres-exporter | Connections, transactions, cache, size |

Dashboards: **CRM services** (the shop live: heatmap and users on the page; then the platform, requests,
release in progress) and **CRM
infrastructure and database**. They are files in `monitoring/grafana/dashboards/`; change them there,
not in Grafana.

## The price of an outage

Read it in Prometheus (`crm:exposed_tnd`) and in the decisions of `release.py`. Grafana does not show it: its
first dashboard is about the visitors.

```
dinars exposed = last known value of open deals x share of the work on deals that fails
```

| Situation | Value of open deals | Failing share | Exposed |
|---|---|---|---|
| Everything works | 152,800 TND (*) | 0% | 0 TND |
| A quarter of the calls fail | 152,800 TND | 25% | 38,200 TND |
| deal-service is gone | 152,800 TND, last known | 100% | 152,800 TND |

(*) Measured with the first demo data. The orders of the shop, which replaced it, total 7,148 TND when open.

The failing share is 100% when Kubernetes reports no available pod for the gateway or deal-service.
Otherwise it is the share of failed calls seen by the gateway over the last minute, once at least 5 have failed: with little
traffic, a single failure would otherwise price every deal. A failure of a
few seconds therefore counts for less than one that lasts, and the figure needs up to a minute to
return to zero after a repair.

It is an exposure, not a loss: the deals still exist, nobody can work on them. It only covers deals,
because the other modules have no value in dinars. The rules are in `monitoring/prometheus/rules.yaml`
and their tests in `rules.test.yaml`.

## Alerts

Read them at http://localhost:9090/alerts, or in Grafana (first dashboard, all but `DealsExposed`). Nothing is sent by email:
there is no Alertmanager.

| Alert | Fires when | Severity |
|---|---|---|
| `DealsExposed` | More than 5,000 TND exposed for 15 s | critical |
| `ServiceUnavailable` | A deployment has no available pod for 15 s | critical |
| `DatabaseDown` | PostgreSQL does not answer for 15 s | critical |
| `HighErrorRate` | More than 5% of the requests to a service fail for 30 s | warning |
| `HighLatency` | 95% of requests take up to more than 1 s, for 1 min | warning |
| `PodRestarting` | More than 2 restarts in 10 min | warning |
| `AutoscalerAtMaximum` | No room left to scale for 5 min | warning |
| `DatabaseConnectionsHigh` | More than 80% of the connections used for 1 min | warning |
| `MonitoringTargetDown` | Prometheus cannot read one of its sources for 1 min | warning |

## Investigate an unhealthy service

1. **Which one?** Grafana, "CRM services": the failing service stands out in *Available pods* or
   *Error rate*.
2. **No pod at all?** `kubectl --context kind-crm -n crm describe deployment <service>`, then
   `describe pod`: the events say why.
3. **Pods running but errors?** Find a failed request and its ID:
   ```bash
   kubectl --context kind-crm -n crm logs -l app=deal-service --tail=-1 | grep '"status": 500' | tail -1
   ```
4. **Follow that request** through every service, exception included:
   ```bash
   kubectl --context kind-crm -n crm logs -l 'tier in (gateway,service)' --tail=-1 --prefix | grep <request_id>
   ```
5. **Slow rather than failing?** "CRM infrastructure": *Time spent waiting for CPU* and
   *Transactions per second* tell a starved container from a busy database.
6. **Did it start with a release?** *Running versions* shows it. Go back with
   `kubectl --context kind-crm -n crm rollout undo deployment/<service>`.

To practise: `kubectl --context kind-crm -n crm scale deployment deal-service --replicas 0`, and
`--replicas 2` to repair.

## Releases that cancel themselves

```bash
uv run --all-packages python scripts/release.py deal-service 0.2.0
```

1. One canary pod of the new version starts beside the stable pods. The Service sends real requests
   to both.
2. Every 5 seconds the script compares the two in Prometheus.
3. It decides, applies the decision, and prints why.

| Decision | When |
|---|---|
| Cancel | The canary never becomes ready, or crashes |
| Cancel | Its error rate is higher than the stable one by more than 3 standard deviations (two-proportion z-test), with at least 5 errors |
| Cancel | It is twice as slow, and at least 100 ms slower (95th percentile) |
| Wait | Same difference with fewer than 5 errors: neither cancelled nor promoted |
| Cancel | After 5 minutes there is still too little traffic to judge, or still a doubt |
| Promote | At least 45 seconds and 100 requests on each side, and none of the above |

Why a statistical test and not "more than 1% of errors"? With a fixed limit, a problem that both
versions share (a slow database, for instance) would be blamed on the new one, and one unlucky request
out of 20 would cancel a good release.

Why is this better than the standard rolling update? Kubernetes only asks a pod "are you ready?". The
faulty version of the demonstration answers yes, and fails only for deals without a closing date: a
rolling update would have given it to everyone.

**Limits.** The canary uses the same database, so a migration must stay compatible with the previous
version. It stays in place when the release is cancelled: the current version accepts a newer database
and restarts normally, and the corrected release must keep the same migration file. A rare fault, below
about 1% of requests, can go unnoticed in 45 seconds. The script runs on the operator's machine, not in the cluster. With one canary pod, the share
of traffic it receives depends on the number of stable pods: about a third with two.
