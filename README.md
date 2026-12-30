# k8s-gitops-platform

A small but complete Kubernetes platform, run the way a production platform is run:
everything is declared in Git, deployed by ArgoCD, observed with Prometheus / Grafana / Loki,
and held to explicit SLOs with alerting. Failures are injected on purpose to check that
they are detected and recovered from.

> Work in progress: see the roadmap below for what is done.

## Why

Building infrastructure is half the job; operating it is the other half. This project focuses on
the operating side: how a change reaches the cluster, how you know the service is healthy,
how you are alerted when it is not, and what happens when something breaks.

## Architecture (target)

```
 git push ──► GitHub Actions ──► image on GHCR ──► tag bump in gitops/
                                                        │
                                   ArgoCD (in cluster) ◄┘  pulls and syncs
                                        │
         ┌──────────────────────────────┼───────────────────────────┐
         ▼                              ▼                           ▼
   catalog-api (Helm)      kube-prometheus-stack            Loki + Alloy
   /metrics, probes        Prometheus, Alertmanager,        logs from every pod
                           Grafana, SLO rules
```

The cluster itself (kind, local) and the ArgoCD bootstrap are created with Terraform.

## Repository layout

| Path         | Content                                                        |
|--------------|----------------------------------------------------------------|
| `app/`       | `catalog-api`, a FastAPI service with Prometheus metrics and fault injection |
| `terraform/` | kind cluster + ArgoCD bootstrap                                |
| `gitops/`    | everything ArgoCD deploys (app of apps)                        |
| `docs/`      | design notes, SLO definitions, post-mortems                    |

## Roadmap

- [x] Demo service with RED metrics (rate, errors, duration), health probes, fault injection
- [ ] Container image + CI (tests, lint, build, push to GHCR)
- [ ] kind cluster and ArgoCD bootstrap with Terraform
- [ ] Helm chart for the service, deployed by ArgoCD (app of apps)
- [ ] kube-prometheus-stack, Loki, Grafana dashboards as code
- [ ] SLOs with multi-window burn-rate alerts
- [ ] Chaos experiments and a written post-mortem

## Run the service locally

```bash
cd app
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q
uvicorn main:app --reload        # http://localhost:8000/docs
```

Fault injection, used later to test the alerts:

```bash
FAULT_LATENCY_MS=400 FAULT_ERROR_RATE=0.05 uvicorn main:app
```
