# Notes Platform — Production 3-Tier Deployment on AWS EKS

> **Status: 🚧 in progress** — this README is rewritten at the end (Phase 9) so it leads
> with results, not with tools. Leave it here for now.

<!--
=====================================================================
TEMPLATE FOR PHASE 9 — do not delete, fill it in as you go
=====================================================================

# Notes Platform — 3-Tier App on AWS EKS

A production-shaped deployment of a 3-tier application (React/HTML frontend → Python
FastAPI → PostgreSQL) on AWS EKS, fully provisioned with Terraform and shipped through
a CI/CD pipeline.

**Result:** deploy time down from ___ to ___, image size down from ___ MB to ___ MB,
and 0 failed requests during rolling deployments.

## Architecture
![architecture](docs/architecture.png)

## Highlights
- Zero-downtime rolling deployments (probes + PDB + topology spread)
- Autoscaling with HPA (proof: __ pods at 500 req/s)
- Persistent PostgreSQL on EBS PVCs — data survives pod/node restarts
- Secrets from AWS Secrets Manager — no credentials in Git
- CI/CD with GitHub Actions using OIDC (no static AWS keys)

## Numbers
| Metric | Before | After |
|--------|--------|-------|
| Image size | ... | ... |
| Deploy time | ... | ... |
| p95 latency @ 500 rps | ... | ... |

## Problems I hit and how I fixed them
1. ...
2. ...

## Run it yourself
...

## What it cost
...

## Teardown
...
=====================================================================
-->

## Repo layout

```
.
├── START-HERE.md          # 👈 read this first, phase by phase
├── BUILD-PLAN.md          # full 9-phase checklist + AWS cost reality
├── app/                   # Python FastAPI service (the "API tier")
│   ├── main.py
│   ├── db.py
│   ├── Dockerfile
│   └── tests/
├── frontend/              # static UI served by nginx (the "web tier")
├── k8s/                   # Kubernetes manifests + kind cluster config
├── helm/                  # Helm chart (Phase 4)
├── terraform/             # AWS infra: VPC, EKS, IAM, ECR (Phase 5)
└── .github/workflows/     # CI/CD (Phase 7)
```

## Current progress

- [x] Phase 0 — setup
- [ ] Phase 1 — application
- [ ] Phase 2 — Docker
- [ ] Phase 3 — Kubernetes (kind)
- [ ] Phase 4 — Helm
- [ ] Phase 5 — Terraform
- [ ] Phase 6 — EKS deploy
- [ ] Phase 7 — CI/CD
- [ ] Phase 8 — Observability
- [ ] Phase 9 — Portfolio polish
