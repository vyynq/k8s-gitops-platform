# Post-mortem: 20% error rate on catalog-api (planned experiment)

| | |
|---|---|
| Date | 2026-12-30 |
| Duration | 18:18:41 to 18:35:28 UTC (17 min of user impact) |
| Impact | 2,288 failed `/api` requests (14.5% of traffic over the window), ~1.5% of the 30-day availability budget |
| Detection | 1h/5m burn-rate page, 13.5 min after impact started |
| Status | reviewed |

## Summary

A planned fault injection (experiment 1 in [experiments.md](experiments.md)) made 20% of
`/api` requests return a 500. The availability page fired after 13.5 minutes and the change
was rolled back through Git; the error rate was back to zero five minutes later. The
alerting worked, but it paged a second time after the fix and kept that page open for
26 minutes.

## Timeline (UTC)

| Time | Event |
|------|-------|
| 18:18:10 | change pushed to `main` |
| 18:18:41 | rollout complete, errors start |
| 18:32:14 | page: `CatalogApiAvailabilityBudgetBurn` (1h/5m) |
| 18:34:58 | rollback pushed (`git revert`) |
| 18:35:28 | rollback live, errors stop |
| 18:36:44 | second page: same alert, 6h/30m window |
| ~18:38:45 | 1h/5m page resolves |
| ~19:01 | 6h/30m page resolves |

## Root cause

The change itself is the planned fault. The interesting findings are in the alerting:

1. **Second page after the fix.** The 6h/30m condition had been pending since 18:21:44 with
   `for: 15m`. It completed its 15 minutes at 18:36:44, after the rollback, while the
   30-minute window still contained the incident. With the default kube-prometheus-stack
   route (`group_by: [namespace]`, and these alerts carry no namespace label), a new alert
   joining the group triggers a fresh notification at the next `group_interval`: whoever is
   already handling the incident would be notified again. There was also no ticket/page
   split: every alert went to the same route.
   Nothing was actually delivered, because the default receiver is `null`. On this local
   cluster "paged" means "a page-severity alert reached Alertmanager".
2. **Slow resolution of the slow page.** By design, the 6h/30m alert only resolves once the
   30-minute window no longer shows a 3% error ratio, about 25 minutes after the errors stop.
3. **Detection delay for mid-sized error rates.** A 20% error rate is a 40x burn. The 1-hour
   window needs about 22 minutes to cross the 14.4x threshold from a clean history. This run
   was faster (13.5 min) only because the window still held errors from an earlier aborted
   attempt.

## What went well

- The page-severity alert fired and reached Alertmanager, with a runbook link in its description.
- Rolling back through Git took 30 seconds to reach the pods. No manual cluster changes were
  needed, and ArgoCD would have undone any.
- The cause was obvious from the change history: one commit lined up with the start of the burn.

## What did not

- A second page for an incident already being handled.
- The aborted first attempt muddied the measurement; experiments should start from a clean
  error history, or account for it.

## Action items

| Action | Type | Status |
|--------|------|--------|
| Route SLO alerts by severity (`page` / `ticket`) and group them by `alertname` + `slo`, so every window of one burn shares a notification thread | mitigate noise | done, see `gitops/values/kube-prometheus-stack.yaml` |
| Inhibit ticket-severity burn alerts while a page is firing for the same SLO | mitigate noise | done |
| Connect real receivers (pager for `page`, chat channel for `ticket`) | detect | open: placeholders on the local cluster |
| Rerun the experiment from a clean 1-hour history to measure detection delay without the head start | detect | open |
| Decide whether ~22 min detection for a 20% error rate is acceptable; if not, add a 2-minute / 10x condition for large, sudden burns | detect | open |
| Node-failure experiment on a two-worker cluster | prevent | open |
