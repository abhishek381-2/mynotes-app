# From Zero to Live on AWS EKS: Full Journey

This document tells the story of building a 3-tier Notes app and shipping it to AWS EKS.
It covers every file, every command, and why each step was done.

---

## 1. What we built

A small Notes app with three tiers:

- Web tier: a static HTML page served by nginx.
- API tier: a Python FastAPI service.
- Data tier: PostgreSQL.

The app runs locally with Docker Compose, on a local Kubernetes cluster (kind), and on AWS EKS.
The same image runs in all three places. Only the config changes.

---

## 2. Repo layout

```
.
├── app/                  # FastAPI service
│   ├── main.py           # HTTP endpoints
│   ├── db.py             # database code
│   ├── requirements.txt  # Python dependencies
│   └── Dockerfile        # multi-stage image
├── frontend/             # static UI
│   ├── index.html
│   ├── nginx.conf
│   └── Dockerfile
├── k8s/                  # raw Kubernetes manifests for kind
├── helm/notes-app/       # Helm chart for reuse
├── terraform/            # AWS infrastructure
├── .github/workflows/    # CI/CD pipeline
├── docker-compose.yml    # local 3-tier run
└── Makefile              # helper commands
```

---

## 3. Phase 0 - Setup

### Goal
Install the tools and set a cost alert before touching AWS.

### Commands
```bash
docker run hello-world
kubectl version --client
kind version
helm version
terraform -version
aws sts get-caller-identity
```

### Why
Each tool must work before you build on top of it.
The AWS identity check proves your CLI credentials work.
The billing budget protects you from a forgotten cluster.

---

## 4. Phase 1 - Build the application

### Files
- `app/requirements.txt` lists the Python packages.
- `app/db.py` holds the database logic.
- `app/main.py` holds the HTTP routes.

### What `app/db.py` does
- `get_engine()` creates the database engine once.
- `wait_for_db()` retries until Postgres answers.
- `init_schema()` creates the `notes` table if it does not exist.
- `list_notes()`, `create_note()`, `delete_note()` run SQL.

### What `app/main.py` does
- `/healthz` returns ok without touching the database.
- `/ready` checks the database.
- `/api/notes` lists notes.
- `POST /api/notes` creates a note.
- `DELETE /api/notes/{id}` deletes a note.
- `/api/info` shows which pod served the request.

### Why healthz and ready are separate
- Liveness (`/healthz`) failing restarts the container.
- Readiness (`/ready`) failing removes the pod from traffic but does not restart it.
- If liveness touched the database, a database outage would restart every API pod.

### Run locally
```bash
cd app
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
SKIP_DB=1 uvicorn main:app --reload
```

### Test without a database
```bash
cd app
SKIP_DB=1 python -m pytest -q
```

### Why SKIP_DB
Tests should not need a running database.
The flag skips the database connection during startup.

---

## 5. Phase 2 - Dockerize

### File: `app/Dockerfile`
This file uses two stages.

Stage 1 (builder):
- Creates a virtualenv.
- Installs the requirements.
- Removes pip after install to reduce scanner findings.

Stage 2 (runtime):
- Upgrades setuptools to fix a CVE.
- Creates a non-root user.
- Copies the virtualenv.
- Copies the app code.
- Runs as the non-root user.

### Why multi-stage
- The final image has no compiler or pip cache.
- The image is smaller and safer.

### Commands
```bash
docker build -t notes-api:v1 ./app
docker images | grep notes-api
docker history notes-api:v1 | head -20
```

### Why record the size
Image size is a resume number.
Smaller images pull faster and start faster.

### File: `frontend/Dockerfile`
- Uses nginx unprivileged.
- Upgrades Alpine packages as root.
- Returns to user 101.
- Copies nginx config and HTML.

### File: `docker-compose.yml`
Brings up all three tiers with one command.

### Commands
```bash
docker compose up --build -d
docker compose logs -f
docker compose down
```

### Check non-root
```bash
docker exec -it <container> whoami
```

---

## 6. Phase 3 - Kubernetes on kind

### File: `k8s/kind-config.yaml`
Defines a local cluster with port mappings.

### Manifests in `k8s/`
- `00-namespace.yaml`: creates the `notes` namespace.
- `01-config.yaml`: ConfigMap and Secret.
- `02-postgres.yaml`: StatefulSet and PVC.
- `03-api.yaml`: Deployment and Service.
- `04-frontend.yaml`: Deployment and Service.
- `05-ingress.yaml`: Ingress rules.
- `06-hpa.yaml`: Horizontal Pod Autoscaler.
- `07-pdb.yaml`: Pod Disruption Budget.

### Commands
```bash
kind create cluster --config k8s/kind-config.yaml
kubectl apply -f k8s/
kubectl get pods -n notes
kubectl get pvc -n notes
```

### Why StatefulSet for Postgres
- It gives a stable pod name.
- It keeps the disk attached to the same pod.

### Why PVC
- The disk lives outside the pod.
- Data survives pod restarts.

### Persistence test
1. Create a note in the app.
2. Delete the Postgres pod.
3. Wait for it to come back.
4. Open the app again.
5. The note is still there.

### Commands for the test
```bash
kubectl delete pod db-0 -n notes
kubectl get pods -n notes -w
```

### Probes
- Startup probe: waits for slow starts.
- Readiness probe: controls traffic.
- Liveness probe: restarts stuck pods.

### HPA
```bash
kubectl autoscale deployment api -n notes --min=2 --max=6 --cpu-percent=70
kubectl get hpa -n notes
```

### Why HPA needs metrics-server
HPA reads CPU and memory from metrics-server.
Without it, autoscaling does not work.

---

## 7. Phase 4 - Helm

### File: `helm/notes-app/Chart.yaml`
Names the chart and sets the version.

### Templates in `helm/notes-app/templates/`
- `api.yaml`: API Deployment and Service.
- `frontend.yaml`: frontend Deployment and Service.
- `db.yaml`: db Service and StatefulSet.
- `config.yaml`: ConfigMap and Secret.
- `ingress.yaml`: Ingress.
- `hpa.yaml`: HPA.
- `pdb.yaml`: PDB.

### Values files
- `values.yaml`: base settings.
- `values-dev.yaml`: local settings.
- `values-prod.yaml`: production settings.
- `values-eks.yaml`: AWS EKS settings.

### Commands
```bash
helm lint helm/notes-app
helm template notes helm/notes-app -f helm/notes-app/values-prod.yaml
helm install notes helm/notes-app -n notes --create-namespace
helm upgrade notes helm/notes-app -n notes
helm history notes -n notes
helm rollback notes 1 -n notes
```

### Why Helm
- One chart, many environments.
- Easy rollback.
- Config stays in values files.

---

## 8. Phase 5 - Terraform

### File: `terraform/main.tf`
Calls three modules: network, eks, ecr.

### Module: network
Creates the VPC, subnets, internet gateway, and NAT gateway.

### Module: eks
Creates the EKS cluster, node group, and EBS CSI add-on.

### Module: ecr
Creates the two image repositories: `notes-api` and `notes-web`.

### File: `terraform/variables.tf`
Holds region, project name, cluster name, node type, and optional S3 bucket.

### File: `terraform/outputs.tf`
Prints cluster name, endpoint, OIDC ARN, ECR URLs, and the kubeconfig command.

### Commands
```bash
cd terraform
terraform init
terraform fmt -check -recursive
terraform validate
terraform plan
terraform apply
```

### Why plan before apply
Plan shows what will change.
It helps you catch mistakes and cost surprises.

### Cost control
- One NAT gateway keeps cost low.
- Destroy the cluster the same day.
- Use t3.small nodes.

---

## 9. Phase 6 - Deploy to EKS

### Connect kubectl
```bash
aws eks update-kubeconfig --name notes-cluster --region ap-south-1
kubectl get nodes
```

### Deploy with Helm
```bash
helm upgrade --install notes helm/notes-app -n notes --create-namespace \
  -f helm/notes-app/values-prod.yaml \
  -f helm/notes-app/values-eks.yaml \
  --set image.api.tag=<sha> \
  --set image.frontend.tag=<sha>
```

### Check the rollout
```bash
kubectl rollout status deployment/api -n notes --timeout=180s
kubectl get pods -n notes -o wide
```

### Open the app
```bash
kubectl port-forward svc/frontend 8081:80 -n notes
```
Then open `http://localhost:8081`.

---

## 10. Phase 7 - CI/CD

### File: `.github/workflows/ci.yml`
Defines three jobs: terraform, build-scan-push, deploy.

### Job: terraform
- Checks formatting.
- Runs init and validate.

### Job: build-scan-push
- Configures AWS credentials with OIDC.
- Logs in to ECR.
- Builds both images.
- Scans both images with Trivy.
- Pushes both images with the git SHA as tag.

### Job: deploy
- Configures AWS credentials with OIDC.
- Updates kubeconfig.
- Runs Helm upgrade with the new image tag.
- Waits for the API rollout.
- Prints pod images.

### Why OIDC
- No static AWS keys in GitHub.
- GitHub assumes an IAM role using a trust policy.

### Why tag with git SHA
- Every image points to one commit.
- Easy to trace and roll back.

### Trivy settings
- `severity: CRITICAL,HIGH`
- `exit-code: 1`
- Fixed by upgrading packages, not by lowering thresholds.

### Prove the pipeline
1. Push a commit to main.
2. Watch the workflow run.
3. Confirm both Trivy scans pass.
4. Confirm both images push to ECR.
5. Confirm the deploy job passes.
6. Confirm pods use the new image tag.

---

## 11. Problems we hit and how we fixed them

1. Missing StorageClass
   - Symptom: PVC stuck in Pending.
   - Fix: created a default `gp3` StorageClass.
   - Why: EKS did not have a default StorageClass.

2. API could not reach the database
   - Symptom: `could not translate host name "db"`.
   - Fix: wait for the database pod to start.
   - Why: the database was not ready when the API started.

3. Missing database table
   - Symptom: `relation "notes" does not exist`.
   - Fix: the API runs `init_schema()` on startup.
   - Why: the table was not created before the first request.

4. Trivy findings in the API image
   - Symptom: CRITICAL or HIGH CVEs.
   - Fix: upgraded FastAPI and setuptools.
   - Why: old packages had known vulnerabilities.

5. Trivy findings in the frontend image
   - Symptom: CRITICAL or HIGH CVEs.
   - Fix: ran `apk upgrade --no-cache` as root.
   - Why: Alpine packages needed updates.

6. OIDC trust policy
   - Symptom: GitHub could not assume the role.
   - Fix: used the immutable GitHub subject ID.
   - Why: the trust policy must match the exact repository and branch.

---

## 12. Command cheat sheet

### Local
```bash
make up          # start all tiers
make down        # stop all tiers
make test        # run tests
make build       # build images
```

### Kubernetes
```bash
kubectl get pods -n notes
kubectl get pvc -n notes
kubectl logs -l app=api -n notes --tail=50
kubectl rollout status deployment/api -n notes
kubectl port-forward svc/frontend 8081:80 -n notes
```

### Helm
```bash
helm list -n notes
helm history notes -n notes
helm rollback notes 1 -n notes
```

### Terraform
```bash
terraform plan
terraform apply
terraform destroy
```

### AWS checks
```bash
aws eks list-clusters --region ap-south-1
aws ecr describe-repositories --region ap-south-1
```

---

## 13. Teardown

Run these when you finish testing:

```bash
helm uninstall notes -n notes
kubectl delete pvc --all -n notes
kubectl delete namespace notes
cd terraform
terraform destroy
```

Then verify:

```bash
aws eks list-clusters --region ap-south-1
aws ecr describe-repositories --region ap-south-1
aws ec2 describe-nat-gateways --filter "Name=state,values=available"
aws ec2 describe-addresses
```

---

## 14. What to record for your resume and LinkedIn

- Image size before and after.
- Deploy time from git push to live.
- Pod count at idle and under load.
- p95 latency at 500 requests per second.
- Total AWS spend.
- At least five problems you fixed and how.
- A screenshot of the green pipeline.
- A screenshot of the app running.
- A 3-minute demo video.

---

## 15. Final note

Build locally first. Touch AWS only for the final demo.
Destroy the cluster the same day.
Record numbers as you go.
Write the README last, after you know the results.
