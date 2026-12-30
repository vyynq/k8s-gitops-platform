# Service level objectives: catalog-api

## What we promise

| SLI | Definition | SLO (30 days) | Error budget |
|-----|------------|---------------|--------------|
| Availability | share of `/api/*` requests that do not return a 5xx | 99.5% | 0.5% of requests (~3.6 h of full outage) |
| Latency | share of `/api/*` requests served in under 300 ms | 99% | 1% of requests |

Only `/api/*` routes count. Health probes and `/metrics` are excluded because they
say nothing about what a user experiences. A 404 on a missing item is a correct
answer, so it does not burn the availability budget.

Both SLIs are measured on the server side, from the `http_requests_total` counter and
the `http_request_duration_seconds` histogram exposed by the service. A real
deployment would add a measurement closer to the user (load balancer or synthetic
probes), since a request that never reaches the pod is invisible here.

## Why 300 ms and 99.5%

`catalog-api` is a read path that a front end would call several times per page.
300 ms keeps a page with a few sequential calls under a second. 99.5% leaves room
for deployments and the occasional bad night on a single small cluster; promising
99.9% here would mean paging on things nobody can fix without more replicas and zones.

The histogram has a bucket boundary at exactly 0.3 s so that the latency SLI is an
exact count, not an interpolation.

## Alerting: multi-window, multi-burn-rate

The burn rate is how fast the budget is being spent relative to plan. A burn rate of
1 spends exactly the whole budget in 30 days; 14.4 spends it in about 2 days.

| Severity | Burn rate | Long window | Short window | Budget spent when it fires |
|----------|-----------|-------------|--------------|----------------------------|
| page     | 14.4      | 1 h         | 5 min        | 2%  |
| page     | 6         | 6 h         | 30 min       | 5%  |
| ticket   | 3         | 1 d         | 2 h          | 10% |
| ticket   | 1         | 3 d         | 6 h          | 10% |

An alert needs both windows above the threshold. The long window shows that the burn is
significant and not a blip; the short window makes the alert resolve within minutes of
the fix instead of staying red for an hour. This is the approach described in the Google
SRE Workbook, chapter 5 ("Alerting on SLOs").

Why not a plain "error rate > 1%" alert: it fires on short spikes that barely touch the
budget, and stays quiet during a slow 0.8% leak that would burn the whole budget in under
three weeks. Burn rates tie the alert to the promise we actually made.

The rules live in [`gitops/platform/slo-catalog-api.yaml`](../gitops/platform/slo-catalog-api.yaml).
Error and slow-request ratios are precomputed as recording rules for each window, which keeps
the alert expressions cheap and the dashboard fast.
