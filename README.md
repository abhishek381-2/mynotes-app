# Notes Platform — 3-Tier App on AWS EKS

[![CI](https://github.com/abhishek381-2/mynotes-app/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/abhishek381-2/mynotes-app/actions/workflows/ci.yml)

A production-shaped 3-tier Notes app (static HTML frontend, FastAPI API, PostgreSQL) deployed to AWS EKS. Terraform provisions the AWS infrastructure. Helm deploys the app. GitHub Actions builds the images, scans them with Trivy, pushes them to Amazon ECR, and deploys them to EKS using OIDC.

**Result:** commit `d946ed4` passed the full pipeline. Both images passed Trivy scans and were pushed to ECR. The deploy job ran Helm upgrade, the API rollout succeeded, and the running pods used image tag `d946ed4`. The app was opened through `kubectl port-forward` on port `8081`. The cluster was destroyed after the deploy proof to keep AWS cost low.

## Architecture

```mermaid
flowchart TB
  User[Browser] --> Ingress[Ingress / AWS ALB]
  Ingress -->|/| FE[Frontend Deployment<br/>nginx, non-root]
  Ingress -->|/api| API[API Deployment<br/>FastAPI, non-root]
  FE -->|API calls| API
  API --> DB[(PostgreSQL StatefulSet<br/>PVC on gp3 StorageClass)]
  HPA[Horizontal Pod Autoscaler<br/>API 3-10 pods] -.-> API
  PDB[Pod Disruption Budget<br/>API minAvailable 2] -.-> API
```

## Tech stack

- Application: FastAPI, PostgreSQL 16, static HTML, nginx
- Containers: Docker, multi-stage builds, non-root users
- Kubernetes: EKS, Deployments, StatefulSet, PVC, Services, Ingress, HPA, PDB, probes
- Infrastructure as Code: Terraform (VPC, EKS, ECR, IAM OIDC)
- Deployment: Helm chart with environment values for dev, prod, and EKS
- CI/CD: GitHub Actions, Docker build, Trivy scan, Amazon ECR, GitHub OIDC
- Cloud region: `ap-south-1`

## CI/CD pipeline

```mermaid
flowchart LR
  Push[Push to main] --> TF[Terraform fmt and validate]
  TF --> Build[Build API and web images]
  Build --> Scan[Trivy scan CRITICAL and HIGH]
  Scan --> PushECR[Push images to Amazon ECR<br/>tag = commit SHA]
  PushECR --> Deploy[Helm upgrade on EKS]
  Deploy --> Rollout[Wait for API rollout]
```

The workflow is in `.github/workflows/ci.yml` and has three jobs:

1. **terraform** — runs `terraform fmt -check -recursive`, `terraform init -backend=false`, and `terraform validate`.
2. **build-scan-push** — authenticates to AWS with GitHub OIDC, logs in to ECR, builds both images, scans both with Trivy at `CRITICAL,HIGH`, and pushes them with the commit SHA as the tag.
3. **deploy** — authenticates with OIDC, updates kubeconfig, runs `helm upgrade --install` with the new image tags, waits for the API rollout, and prints the pod images.

Trivy uses `severity: CRITICAL,HIGH` and `exit-code: 1`. I fixed vulnerabilities by upgrading packages, not by lowering the scan threshold.

## What runs in the cluster

- Namespace: `notes`
- Frontend: nginx Deployment, 3 replicas in prod values, runs as uid 101
- API: FastAPI Deployment, 3 replicas in prod values, runs as uid 1001
- Database: PostgreSQL StatefulSet, 1 replica, PVC on the `gp3` StorageClass
- Health checks: `/healthz` for liveness, `/ready` for readiness (checks the database)
- Autoscaling: HPA for the API, 3 to 10 replicas, 65% CPU target
- Availability: Pod Disruption Budget for the API, `minAvailable: 2`
- Rolling updates: `maxUnavailable: 0`, `maxSurge: 1`

## Verified results

- Terraform formatting and validation passed in CI.
- `build-scan-push` passed and pushed both images to ECR.
- `deploy` passed and `kubectl rollout status deployment/api` succeeded.
- Pods used image tag `d946ed4`.
- The app opened on `http://localhost:8081` through port-forward and returned the notes page.
- The database had the `notes` table and the API returned data.
- The EKS cluster was destroyed after verification to stop AWS charges.

## Screenshots

### Running app

![Notes app running on EKS](docs/screenshots/app.jpg)

### CI/CD pipeline

![GitHub Actions pipeline passing](docs/screenshots/pipeline.jpg)

Pipeline run #7 on commit `d946ed4` passed all three jobs in 43 seconds: Terraform check, build/scan/push, and deploy to EKS.

## Problems I hit and how I fixed them

1. **Trivy found vulnerabilities in the API image** — upgraded FastAPI to `0.165.0`, upgraded setuptools to `84.2.1`, and removed pip from the runtime virtual environment. A phantom setuptools finding came from pip's vendored `bom.cdx.json`; removing pip removed it.
2. **Trivy found vulnerabilities in the frontend image** — ran `apk upgrade --no-cache` as root in the Dockerfile, then returned to non-root user `101`.
3. **Database PVC stayed Pending** — EKS had no default StorageClass. Created a `gp3` StorageClass so the PVC could bind.
4. **API failed with `relation "notes" does not exist`** — the API now runs `init_schema()` on startup, and the table was created before the first request.
5. **API could not reach the database** — the API waits for the database with `wait_for_db()` before starting traffic handling.
6. **OIDC role assumption failed** — the trust policy used the exact GitHub subject ID for the `main` branch.
7. **Rollout timed out** — the API waited for the database and a bound PVC. After fixing storage and schema initialization, the rollout completed.

## Repo layout

```text
.
├── .github/workflows/ci.yml   # Terraform check, build, Trivy scan, ECR push, EKS deploy
├── app/                       # FastAPI API, database code, Dockerfile, tests
├── frontend/                  # Static HTML UI served by nginx
├── helm/notes-app/            # Helm chart and values for dev, prod, EKS
├── k8s/                       # Raw Kubernetes manifests for local kind cluster
├── kind/                      # kind cluster config
├── load/                      # k6 load test script
├── terraform/                 # VPC, EKS, ECR, IAM OIDC modules
├── docker-compose.yml         # Local 3-tier run
├── JOURNEY.md                 # Full start-to-deploy journey with commands and explanations
├── BUILD-PLAN.md              # 9-phase build checklist and AWS cost notes
└── Makefile                   # Helper commands
```

## Run it locally

```bash
# Start all three tiers locally
docker compose up --build -d

# Run the API tests
cd app && SKIP_DB=1 python -m pytest -q
```

For the full AWS and EKS steps, read [JOURNEY.md](JOURNEY.md).

## AWS cost control and teardown

The cluster was torn down after the deploy proof. Main cost controls:

- one NAT gateway
- `t3.small` worker nodes
- destroy the cluster on the same day

Teardown commands:

```bash
helm uninstall notes -n notes
kubectl delete pvc --all -n notes
kubectl delete namespace notes
cd terraform
terraform destroy
```

## Project status

- [x] Phase 0 — setup
- [x] Phase 1 — application
- [x] Phase 2 — Docker
- [x] Phase 3 — Kubernetes (kind)
- [x] Phase 4 — Helm
- [x] Phase 5 — Terraform
- [x] Phase 6 — EKS deploy
- [x] Phase 7 — CI/CD
- [ ] Phase 8 — Observability (API exposes `/metrics`; full dashboard not installed)
- [x] Phase 9 — Portfolio polish
