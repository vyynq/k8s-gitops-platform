# Runbook: catalog-api

Linked from the alert annotations. Start from the dashboard
**catalog-api / SLOs and RED** in Grafana.

```bash
export KUBECONFIG=~/.kube/kind-platform.kubeconfig
kubectl -n monitoring port-forward svc/monitoring-grafana 3000:80          # http://localhost:3000
kubectl -n monitoring port-forward svc/monitoring-kube-prometheus-prometheus 9090
kubectl -n argocd port-forward svc/argocd-server 8080:80                   # http://localhost:8080
```

## availability-budget-burn

`CatalogApiAvailabilityBudgetBurn`: too many `/api` requests return a 5xx.

1. **Was something just deployed?** Check the ArgoCD history of the `catalog-api`
   application and `git log -- gitops/ charts/ app/`. Most incidents follow a change.
   If one lines up with the start of the burn, revert it in Git (`git revert <sha>`,
   push) and let ArgoCD roll back. Do not patch the cluster by hand: ArgoCD's self-heal
   would undo it, and the fix would be lost from history.
2. **Which routes fail?** "Responses by status" panel, or
   `sum by (route, status) (rate(http_requests_total{job="catalog-api"}[5m]))`.
   One route failing points to code; every route failing points to the pods or below.
3. **Are pods healthy?** `kubectl -n catalog get pods` and the "Container restarts" panel.
   Restarts plus `OOMKilled` in `kubectl describe pod` means the memory limit is too low.
4. **What do the logs say?** In Grafana Explore, Loki:
   `{namespace="catalog", app="catalog-api"} |= "500"`.
5. Once the error rate is back to normal, the 5-minute window drops first and the alert
   resolves. Write a post-mortem if the page fired (template in `docs/postmortem-template.md`).

## latency-budget-burn

`CatalogApiLatencyBudgetBurn`: too many `/api` requests take more than 300 ms.

1. Check for a recent change, as above.
2. **Is the service saturated?** "CPU by pod" and "Available replicas" panels. If the HPA
   is at `maxReplicas` and CPU is high, raise `autoscaling.maxReplicas` in
   `gitops/values/catalog-api.yaml`.
3. **Is the node saturated?** `kubectl top nodes`. On the local kind cluster, slowness
   that shows up on every service at once usually means Docker is short on memory or CPU,
   not that catalog-api regressed.
4. **Is latency injected?** `kubectl -n catalog get deploy catalog-api -o yaml | grep -A1 FAULT_`
   should show zeros outside of experiments.
