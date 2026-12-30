# k8s-gitops-platform

A small Kubernetes platform, run the way a production platform is run: everything is declared
in Git and deployed by ArgoCD, the service is observed with Prometheus, Grafana and Loki, it is
held to explicit SLOs with burn-rate alerting, and failures are injected on purpose to check
that they are caught.

Building infrastructure is half the job; this project is about the other half. How does a
change reach the cluster? How do you know the service is healthy? When are you alerted, and
what happens once something breaks?

## Results so far

Measured on the local cluster, details in [docs/experiments.md](docs/experiments.md):

| Experiment | Result |
|------------|--------|
| 20% of requests fail, change shipped through Git | page-severity alert after 13.5 min; rollback through Git live in 30 s; [post-mortem](docs/postmortem-2026-12-30-error-injection.md) found a second page firing after the fix, now addressed in the Alertmanager routing |
| Pods deleted one by one under load (8 deletions in 3.5 min, 2 replicas) | 1,500 / 1,500 client requests succeeded |

## Architecture

```
 git push ──► GitHub Actions ──► image on GHCR ──► tag bump in gitops/values
   │          (lint, tests,      (Trivy scan)            │
   │           kubeconform)                              ▼
   └──────────────────────────────────────────► ArgoCD (app of apps)
                                                         │ syncs
       ┌──────────────────────┬──────────────────────────┼──────────────────────┐
       ▼                      ▼                          ▼                      ▼
  catalog-api           kube-prometheus-stack        Loki + Alloy         metrics-server
  Helm chart: HPA,      Prometheus, Alertmanager,    logs of every pod    (HPA input)
  PDB, probes,          Grafana, SLO rules,
  ServiceMonitor        dashboards as code
```

Terraform creates the kind cluster and installs ArgoCD with a root application. Nothing
else is applied by hand: every component is an ArgoCD `Application` under
[`gitops/apps`](gitops/apps), and its configuration lives in [`gitops/values`](gitops/values).
Undoing a change is `git revert`.

## SLOs

| SLI | SLO over 30 days |
|-----|------------------|
| `/api` requests that do not return a 5xx | 99.5% |
| `/api` requests served in under 300 ms | 99% |

Alerting uses multi-window, multi-burn-rate rules (Google SRE Workbook): two page-severity
conditions (14.4x over 1h/5m, 6x over 6h/30m) and two ticket-severity ones (3x over 1d/2h,
1x over 3d/6h). The reasoning, and why this beats an "error rate > 1%" alert, is in
[docs/slo.md](docs/slo.md). The rules are in
[`gitops/platform/slo-catalog-api.yaml`](gitops/platform/slo-catalog-api.yaml); what to do
when one fires is in the [runbook](docs/runbook.md).

## Repository layout

| Path | Content |
|------|---------|
| `app/` | `catalog-api`: FastAPI service with RED metrics, health probes and fault injection (`FAULT_ERROR_RATE`, `FAULT_LATENCY_MS`) |
| `charts/catalog-api/` | Helm chart: rolling updates with no unavailable pod, HPA, PDB, spread across nodes, restricted security context, ServiceMonitor, optional load generator |
| `terraform/` | kind cluster + ArgoCD bootstrap |
| `gitops/apps/` | ArgoCD applications (app of apps) |
| `gitops/values/` | values for each component, including the image tag pinned by CI |
| `gitops/platform/` | SLO recording and alerting rules, Grafana dashboard |
| `docs/` | SLO rationale, runbook, experiments, post-mortems |
| `.github/workflows/` | CI (lint, tests, chart and Terraform validation) and release (build, scan, promote) |

## Run it

Requirements: Docker (6 GB of memory for the whole stack), Terraform, kubectl, Helm, kind.

```bash
cd terraform
terraform init
terraform apply                      # ~5 min: cluster, ArgoCD, then ArgoCD syncs the rest
export KUBECONFIG=$(terraform output -raw kubeconfig_path)
kubectl -n argocd get applications   # all Synced / Healthy after a few minutes
```

| UI | Command | URL |
|----|---------|-----|
| ArgoCD | `kubectl -n argocd port-forward svc/argocd-server 8080:80` | http://localhost:8080 (admin password: `kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' \| base64 -d`) |
| Grafana | `kubectl -n monitoring port-forward svc/monitoring-grafana 3000:80` | http://localhost:3000, dashboard "catalog-api / SLOs and RED" |
| Prometheus | `kubectl -n monitoring port-forward svc/monitoring-kube-prometheus-prometheus 9090` | http://localhost:9090/alerts |

Until the release pipeline has pushed an image, build it locally and load it into kind:

```bash
docker build -t ghcr.io/vyynq/catalog-api:dev app/
kind load docker-image ghcr.io/vyynq/catalog-api:dev --name platform
```

The service on its own:

```bash
cd app && python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt && pytest -q
uvicorn main:app --reload            # http://localhost:8000/docs
```

## Design notes

- **Terraform stops at ArgoCD.** Terraform is good at creating the cluster and bad at
  continuously reconciling what runs in it. Splitting the two keeps a single source of
  truth for workloads (Git) and avoids Terraform and ArgoCD fighting over the same objects.
- **Upstream charts, local values.** ArgoCD multi-source applications pull the official
  charts and read values from this repository, so upgrading a component is a one-line
  version bump in a reviewed commit.
- **Route templates as metric labels.** The service labels metrics with
  `/api/items/{item_id}`, not the raw path, to keep series cardinality bounded.
- **Sized for a laptop.** One worker node, trimmed resource requests, Loki in single-binary
  mode. Three nodes on 4 GB of Docker memory starved the control plane; see the commit history.

## Roadmap

- [x] Demo service with RED metrics, probes and fault injection
- [ ] CI and release pipeline (tests, lint, kubeconform, Trivy, GitOps promotion): written, first runs pending
- [x] kind cluster and ArgoCD bootstrap with Terraform
- [x] Helm chart deployed by ArgoCD (app of apps)
- [x] kube-prometheus-stack, Loki, Alloy, dashboards as code
- [x] SLOs with multi-window burn-rate alerts, severity-based routing
- [x] Chaos experiments and a post-mortem
- [ ] Node-failure experiment on a two-worker cluster
- [ ] Blackbox probing, to measure availability from the client side
- [ ] Real alert receivers (pager and chat)
