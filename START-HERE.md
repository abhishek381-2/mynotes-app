# ▶ START HERE — Phase 0 & 1

Do these in order. Tick each box. Don't skip ahead — Phase 3 will punish you if the
app does not work locally first.

---

## PHASE 0 — Setup (today, ~1 hour)

### 1. Install the tools

**Check what you already have:**
```bash
docker --version
kubectl version --client
kind version
helm version
terraform -version
aws --version
```

**If something is missing:**

| Tool | Windows | macOS | Linux (Ubuntu/Debian) |
|------|---------|-------|----------------------|
| Docker | Docker Desktop | Docker Desktop / `colima` | `sudo apt install docker.io` |
| kubectl | `choco install kubernetes-cli` | `brew install kubectl` | [official docs](https://kubernetes.io/docs/tasks/tools/install-kubectl-linux/) |
| kind | `choco install kind` | `brew install kind` | `go install sigs.k8s.io/kind@latest` |
| helm | `choco install kubernetes-helm` | `brew install helm` | [official docs](https://helm.sh/docs/intro/install/) |
| terraform | `choco install terraform` | `brew tap hashicorp/tap && brew install hashicorp/tap/terraform` | [releases page](https://developer.hashicorp.com/terraform/install) |
| aws cli | [MSI installer](https://aws.amazon.com/cli/) | `brew install awscli` | `sudo apt install awscli` |

### 2. Verify Docker works
```bash
docker run --rm hello-world
```
If this fails on Windows, make sure Docker Desktop is **running** and WSL2 backend is enabled.

### 3. Configure AWS (do NOT create any resource yet)
```bash
aws configure
# Access key, secret, region: ap-south-1, output: json

aws sts get-caller-identity   # must print your account id
```

### 4. 💸 SET THE BUDGET — do not skip this
AWS Console → **Billing and Cost Management** → **Budgets** → **Create budget**
- Type: **Cost budget**
- Amount: **$5** (≈ ₹450)
- Alert threshold: **80%**
- Email: your email

Also: **Billing preferences** → enable **"Receive Billing Alerts"**.

Why $5 and not $1: a single EKS demo day can legitimately cost ₹60–120. A $1 alarm
would fire constantly and you would start ignoring it. $5 catches the real disasters
(a forgotten NAT gateway at ~₹2,900/month).

### 5. Create the GitHub repo
```bash
git init
git add .
git commit -m "chore: project scaffold (app, docker, build plan)"
git branch -M main
git remote add origin https://github.com/<your-username>/notes-platform-eks.git
git push -u origin main
```

---

## PHASE 1 — Run the app locally (2–3 days)

Goal: understand the application **before** you containerize it.

### Step 1.1 — Read the code (30 min, no typing)

Open and read these in order:
1. `app/main.py` — endpoints and the middleware
2. `app/db.py` — connection + retry logic
3. `frontend/index.html` — how the browser calls the API

**You must be able to answer:**
- What is the difference between `/healthz` and `/ready`? *(hint: read the docstring)*
- Why does `wait_for_db()` retry instead of failing immediately?
- Where does the database password come from? *(is it in the code?)*

### Step 1.2 — Run the API locally (no Docker)

```bash
cd app
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

You need Postgres running. Easiest way — just the DB in Docker:
```bash
docker run -d --name pg \
  -e POSTGRES_USER=notes \
  -e POSTGRES_PASSWORD=notes \
  -e POSTGRES_DB=notes \
  -p 5432:5432 \
  postgres:16-alpine
```

Now start the API:
```bash
DATABASE_URL="postgresql+psycopg2://notes:notes@localhost:5432/notes" \
  uvicorn main:app --reload --port 8000
```

**Test it (use a second terminal):**
```bash
curl localhost:8000/healthz
curl localhost:8000/ready

# create a note
curl -X POST localhost:8000/api/notes \
  -H 'Content-Type: application/json' \
  -d '{"title":"My first note","body":"it works"}'

# list notes
curl localhost:8000/api/notes
```

Open http://localhost:8000/docs — FastAPI gives you a free interactive UI. Try POST from there.

✅ **Checkpoint:** `GET /api/notes` returns the note you created.

### Step 1.3 — Run the tests

```bash
SKIP_DB=1 python -m pytest -q
# expected: 5 passed
```

**Understand `SKIP_DB`:** it exists so tests don't need a database. This is a real
production pattern — painful dependencies get mocked or skipped in unit tests.

### Step 1.4 — Prove the data really lives in Postgres

```bash
docker exec -it pg psql -U notes -d notes -c "SELECT * FROM notes;"
```
You should see your row. **The API does not store anything in memory** — this matters
in Phase 3 when you delete a pod.

### Step 1.5 — Break it on purpose (this is where learning happens)

| Experiment | What to do | What to observe |
|-----------|------------|-----------------|
| DB is down | `docker stop pg` then `curl localhost:8000/ready` | 503 — readiness fails, but the process stays alive |
| DB comes back | `docker start pg`, wait, `curl /ready` | back to 200 |
| Wrong password | restart the API with a bad `DATABASE_URL` | retry loop in the logs, then a clear error |
| Validation | `POST` with `{"title": ""}` | 422 from pydantic |

**Write down what you saw.** This becomes your "Problems I hit" section.

---

## PHASE 2 — Dockerize (next 2–3 days)

### Step 2.1 — Bring up all three tiers
```bash
cd ..                       # back to project root
docker compose up --build -d
docker compose ps
```

Open **http://localhost:8080** → create a note → refresh → it's there.

### Step 2.2 — Measure the image (your first resume number) ⭐
```bash
docker images | grep notes-
# RECORD THIS:  notes-api  ...  ___ MB
```

Now look at *why* it's that size:
```bash
docker history notes-api:v1
```
Note the big layers. The Postgres client library and the venv are the heavy ones.

### Step 2.3 — Prove it is not running as root
```bash
docker compose exec api whoami
# must print: app    (not root)
```

### Step 2.4 — Try to make it smaller (experiment)

Ideas, easiest first:
1. Add `--no-install-recommends` (n/a for pip) → skip
2. Switch base to `python:3.12-alpine` → **may break** `psycopg2-binary` (musl). Real-world
   lesson: alpine is not automatically better.
3. Remove the `tests/` folder from the image via `.dockerignore` ✅ (already done)
4. Remove build caches ✅ (already done)
5. Use `--workers 1` and scale with replicas instead (Kubernetes way) — record the difference

**Record:** before ____ MB → after ____ MB.

### Step 2.5 — Compose experiments

| Experiment | Command | Observe |
|-----------|---------|---------|
| Kill the API container | `docker compose restart api` | frontend shows an error briefly, then recovers |
| Kill the DB | `docker compose stop db` | API logs the retry loop |
| Persistence | `docker compose down` (no `-v`), then `up` | your notes are still there |
| Real destroy | `docker compose down -v` | notes are gone (volume deleted) |

Understanding the `-v` flag difference is exactly the same concept as a Kubernetes PVC.

---

## ✅ Phase 1–2 done when:

- [ ] `curl localhost:8000/api/notes` works without Docker
- [ ] `pytest` shows 5 passed
- [ ] `docker compose up` → app works at http://localhost:8080
- [ ] You recorded the image size
- [ ] `docker compose exec api whoami` prints `app`
- [ ] You can explain `/healthz` vs `/ready` out loud in 30 seconds
- [ ] Everything is committed and pushed to GitHub
- [ ] **The AWS budget alarm exists**

---

## 🆘 When something breaks

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `connection refused` on :5432 | Postgres container not up yet | `docker compose ps`, check the healthcheck |
| API keeps restarting | DB not reachable / wrong URL | `docker compose logs api` — read the retry lines |
| `ModuleNotFoundError: psycopg2` | wrong venv activated | `which python`, re-activate `.venv` |
| Port already in use | old container still running | `docker ps`, `docker stop <id>` |
| `docker compose up` builds forever | first build, pip downloading | normal, 1–3 min |
| Windows: slow builds | WSL2 file system | keep the project inside the WSL2 home directory |

**Rule:** read the *first* error line. It almost always names the real problem.
