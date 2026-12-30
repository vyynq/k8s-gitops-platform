# Experiments

Each experiment states what we expect, runs on the local kind cluster
(1 control plane + 1 worker, Docker with 6 GB) with the load generator on, and records
what actually happened. Times are UTC, 2026-12-30.

## 1. 20% of requests fail: does the SLO alerting catch it?

**Hypothesis.** A change that makes 20% of `/api` requests fail burns the availability
budget 40 times too fast (0.20 / 0.005). The 1h/5m page should fire; the expected delay is
`14.4 / 40 × 60 min ≈ 22 min` for the 1-hour window to cross its threshold, plus the 2-minute
`for`. Rolling back through Git should clear the page within minutes.

**Method.** Fault injected and removed only through Git, like any other change:
`faults.errorRate: 0.2` in `gitops/values/catalog-api.yaml` (commit `7f6bc68`), then
`git revert` (commit `a645e2a`). Error ratios and alert states were sampled every 30 s
from the Prometheus API.

**Results.**

| Time | Event |
|------|-------|
| 18:18:10 | fault commit pushed |
| 18:18:41 | ArgoCD has rolled out the new pods (31 s) |
| 18:21:44 | 6h/30m page condition true (pending, `for: 15m`) |
| 18:32:14 | **1h/5m page fires**, received by Alertmanager |
| 18:34:58 | revert pushed |
| 18:35:28 | pods back to `errorRate: 0` (30 s) |
| 18:36:44 | **6h/30m page fires, two minutes after the fix** |
| ~18:38:45 | 1h/5m page resolves |
| 18:40:33 | 5-minute error ratio back to 0 |
| ~19:01 | 6h/30m page resolves, 26 min after the fix |

- 2,288 of 15,774 `/api` requests failed during the experiment, about 1.5% of the 30-day
  availability budget at the observed ~11 req/s.
- Detection took 13.5 min, faster than the 22 min predicted. The 1-hour window still held
  errors from an aborted first attempt an hour earlier (it started at 3.5% instead of 0),
  so this run understates the delay. On a clean history, expect ~22-24 min for an error
  rate of this size.
- The 1d/2h ticket alert fired as well and is still active: correct, since the budget
  really was spent, and it is a ticket, not a page.

**What we learned.** Detection and recovery work, and the GitOps path is fast in both
directions (~30 s from push to pods). Two things are worth acting on, see the
[post-mortem](postmortem-2026-12-30-error-injection.md): a second page after mitigation,
and the detection delay for mid-sized error rates.

### Aborted first attempt (17:30)

With 4 GB given to Docker, the rollout of the faulty version never completed: readiness and
liveness probes timed out on healthy pods (1 s default timeout), pods restarted, and the new
ReplicaSet stayed unready. The experiment was reverted and the results discarded. It led to
two changes: probe timeouts raised to 3 s with a more tolerant liveness probe (`5913ba6`),
and the cluster reduced to one worker node.

## 2. Pods deleted under load: do users notice?

**Hypothesis.** With 2 replicas, readiness probes, a PodDisruptionBudget and
`maxUnavailable: 0`, deleting pods one at a time should cause no failed requests.

**Method.** A client pod inside the cluster sent 1,500 requests to the service
(`wget`, 2 s timeout, one every ~0.2 s) and counted failures on the client side, which
also catches connection errors that the server-side metrics cannot see. Meanwhile one
running `catalog-api` pod was deleted every 25 s, eight times between 18:42:35 and 18:45:32.

**Result.** 1,500 / 1,500 requests succeeded, 0 failures.

**Caveat.** `kubectl delete pod` is a graceful termination. A node crash or an OOM kill
gives no time to drain connections; that needs a two-worker cluster
(`worker_count = 2`) and is the next experiment to run.
