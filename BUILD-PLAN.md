# 🏗 Project 1 — Production 3-Tier Platform on EKS
## Build plan (tick these off one by one)

> **Golden rule for this project:** build everything **locally first** (free), and touch AWS
> only for the final demo. 95% of your learning — and 100% of your screenshots — can be produced
> on a free local cluster.

---

## 💰 THE MONEY REALITY (read before you create anything in AWS)

You are on the **free tier**. Here is what that does and does not cover:

| Resource | Free tier? | Real cost | Notes |
|----------|-----------|-----------|-------|
| **EKS control plane** | ❌ **NO** | **$0.10/hr ≈ ₹8.8/hr** | The moment the cluster exists, the meter runs |
| EC2 worker nodes (t3.micro) | ⚠️ partially | Free tier covers 750 hrs/mo of t2.micro/t3.micro **for EC2**, but EKS system pods need more RAM → realistically use **t3.small/t3.medium** (~₹1.7/hr each) |
| **NAT Gateway** | ❌ NO | **$0.045/hr ≈ ₹4/hr** | ~₹2,900/month if left running. We will **avoid or delete fast** |
| Application Load Balancer | ❌ NO | ~$0.0225/hr ≈ ₹2/hr | Created by the Ingress |
| EBS volumes | ✅ 30 GB free | ~₹0 | Fine |
| Data transfer | ✅ 100 GB/mo | — | Fine |
| CloudWatch logs | ⚠️ 5 GB | — | Fine |

**Practical plan:**
- **Weeks 1–3: ₹0.** Everything on `kind` (Kubernetes in Docker) on your laptop.
- **Week 4: one "EKS demo day", 3–4 hours.** Expected total: **₹60–120**.
- Then `terraform destroy` the same day and verify in the console.

**Non-negotiable safety steps (do these TODAY, before anything else):**
1. AWS Console → **Billing → Budgets → Create budget** → **$5 (≈₹450)** → email alert at 80%.
2. Also enable **Billing alerts** for "estimated charges".
3. Never leave a cluster running overnight. Ever.
4. After every session run the **teardown checklist** (bottom of this file).

---

## 📚 What you will learn in this project

Docker (multi-stage, non-root, layering) · Kubernetes (Deployments, Services, StatefulSets, PVC,
probes, HPA, PDB, topology spread) · Helm · Terraform (VPC, EKS, IAM/IRSA, ECR, ALB) ·
Ingress + TLS · CI/CD with GitHub Actions · basic observability.

---

## ✅ PHASES

### Phase 0 — Setup (half a day)
- [ ] Docker Desktop / Docker Engine installed and working (`docker run hello-world`)
- [ ] `kubectl` installed (`kubectl version --client`)
- [ ] `kind` installed (`kind version`)
- [ ] `helm` installed (`helm version`)
- [ ] `terraform` installed (`terraform -version`)
- [ ] `aws` CLI installed and configured (`aws sts get-caller-identity` must work)
- [ ] **Billing budget created** ⚠️
- [ ] Git repo created on GitHub, this folder pushed

**Done when:** every version command prints something, and the budget exists.

---

### Phase 1 — Build the application (2–3 days)
> We build a simple **Notes app**: browser → API → Postgres. That is the "3 tiers".

- [ ] Run the API locally without Docker (`uvicorn`) — understand the endpoints
- [ ] Run Postgres in Docker
- [ ] Point the API at Postgres via `DATABASE_URL`
- [ ] Confirm: create a note, list notes (data actually lands in Postgres)
- [ ] Read `app/main.py` and be able to explain every endpoint
- [ ] Understand `/healthz` vs `/ready` (why they are different)

**Files:** `app/main.py`, `app/db.py`, `app/requirements.txt`

**Done when:** `curl localhost:8000/api/notes` returns `[]`, and a POST then GET shows your note.

---

### Phase 2 — Dockerize (2–3 days)
- [ ] Write `app/Dockerfile` (multi-stage)
- [ ] Build it: `docker build -t notes-api:v1 ./app`
- [ ] **Record the image size** → this is your first resume number
- [ ] Run it standalone, connected to Postgres via `docker network`
- [ ] Write `docker-compose.yml` and bring up all 3 tiers with one command
- [ ] Check the container does **not** run as root: `docker exec -it <id> whoami`
- [ ] Inspect layers: `docker history notes-api:v1` — find what is big

**Screenshot to save:** `docker images` showing the final size.

---

### Phase 3 — Run it on Kubernetes locally (kind) (3–4 days)
- [ ] Create a kind cluster (`kind create cluster --config k8s/kind-config.yaml`)
- [ ] Write manifests in `k8s/`: Namespace, ConfigMap, Secret, Postgres StatefulSet + PVC,
      API Deployment + Service, frontend Deployment + Service
- [ ] `kubectl apply -f k8s/` and get the whole app running
- [ ] **Break it deliberately:** delete a pod → see it come back (self-healing)
- [ ] **Test persistence:** create a note → delete the Postgres pod → note is still there ⭐
- [ ] Add `resources.requests/limits` and probes
- [ ] Add HPA (`kubectl autoscale deployment notes-api --min=2 --max=6 --cpu-percent=70`)
- [ ] Verify HPA needs metrics-server: `kubectl top pods`
- [ ] Load test with k6/locust → watch pods scale ⭐
- [ ] Install ingress-nginx in kind → access via `notes.localhost`

**Screenshots:** `kubectl get pods` scaling, `kubectl describe pod` showing probes,
note survives pod deletion.

---

### Phase 4 — Helm chart (2–3 days)
- [ ] `helm create notes-app`, then delete everything you don't need
- [ ] Convert the manifests into templates (`{{ .Values.image.tag }}` etc.)
- [ ] `values-dev.yaml` and `values-prod.yaml` (different replicas/resources)
- [ ] `helm install`, `helm upgrade`, `helm rollback` — all three tested
- [ ] Prove rollback: deploy a broken image tag → `helm history` → `helm rollback` ⭐
- [ ] `helm lint` and `helm template` to preview output

---

### Phase 5 — Terraform the AWS infrastructure (3–5 days) 💸 *start the meter*
> Do all of this with `terraform plan` only. **Do not `apply` until Phase 6 day.**

- [ ] `terraform/` with `modules/network` (VPC, public+private subnets, IGW, **single NAT**)
- [ ] `modules/eks` (cluster + one managed node group, t3.small ×2)
- [ ] `modules/ecr` (image repo)
- [ ] IAM: cluster role + node role; **IRSA** for the app (S3 access later)
- [ ] EBS CSI driver add-on enabled
- [ ] `terraform plan` → read every line → how many resources?
- [ ] **Cost check** before applying: estimate hourly burn

---

### Phase 6 — Deploy to EKS (demo day) (1 day, then DESTROY)
- [ ] `terraform apply` (record the start time)
- [ ] `aws eks update-kubeconfig --name notes-cluster --region ap-south-1`
- [ ] Install AWS Load Balancer Controller
- [ ] `helm install` the app with production values
- [ ] Get the ALB URL, open the app in a browser ⭐ **screenshot**
- [ ] Optional TLS: request an ACM cert, wire it to the Ingress
- [ ] Load test again on EKS → HPA scales → **screenshot**
- [ ] Push a broken version → rolling update fails → rollback ⭐
- [ ] **`terraform destroy` — same day.** Verify in console.

---

### Phase 7 — CI/CD (2–3 days)
- [ ] GitHub Actions: build → Trivy scan → push to ECR (tag = git SHA)
- [ ] `helm upgrade` from the pipeline
- [ ] Use **GitHub OIDC** to assume an AWS role instead of static keys ⭐
- [ ] Add `terraform fmt -check` + `validate` on the infra folder
- [ ] Prove: commit → pipeline runs → new pod running with the new SHA

---

### Phase 8 — Observability (basic) (1–2 days)
- [ ] Install `kube-prometheus-stack` (Helm)
- [ ] Import/create a Grafana dashboard: request rate, error rate, p95 latency
- [ ] Screenshot the dashboard **during** your load test

---

### Phase 9 — Portfolio polish (1–2 days) ⭐ *this is what gets interviews*
- [ ] README rewritten to **lead with results** (numbers first)
- [ ] Architecture diagram (draw.io or Mermaid)
- [ ] **"Problems I hit and how I fixed them"** section — at least 5 real ones
- [ ] Before/after table (image size, deploy time, pod count under load)
- [ ] `screenshots/` folder with 6–8 real images
- [ ] 3-minute screen recording (unlisted YouTube) linked in the README
- [ ] Cleanup section: "how I destroyed it and what it cost"

---

## 🧾 Teardown checklist (run after EVERY AWS session)

```bash
cd terraform
terraform destroy -auto-approve

# then verify manually — these are the things people forget:
aws eks list-clusters                       # must be empty
aws ec2 describe-instances --filters "Name=instance-state-name,values=running" \
  --query 'Reservations[].Instances[].InstanceId'          # no stray nodes
aws ec2 describe-nat-gateways --filter "Name=state,values=available"  # NAT gone
aws ec2 describe-addresses                  # no unattached EIPs (they cost money!)
aws elbv2 describe-load-balancers           # ALBs gone
aws ec2 describe-volumes --filters "Name=status,values=available"     # no orphan EBS
aws ecr describe-repositories               # delete repos you don't need
```

If anything is left behind, delete it **now**. Orphaned NAT gateways and EIPs are the classic
₹3,000/month surprise.

---

## 📈 Numbers to record as you go (you'll need them for the resume)

| Metric | Before | After |
|--------|--------|-------|
| Docker image size | ____ MB | ____ MB |
| App start → serving traffic | ____ s | ____ s |
| Rolling deploy duration | ____ s | ____ s |
| Failed requests during deploy | ____ | ____ |
| Pods at idle / under load | ____ | ____ |
| p95 latency at 500 req/s | ____ ms | ____ ms |
| Time from `git push` to live | ____ min | ____ min |
| Total AWS spend for the project | | ₹____ |

Fill these in **as you build**. If you leave it to the end you will have invented numbers, and an
interviewer can tell.
