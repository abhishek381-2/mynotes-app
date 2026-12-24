# 🏃 Run the app locally — copy-paste instructions
### Phase 1 & 2. Windows first, macOS/Linux notes at the end.

> **You do NOT write this application.** It is already in `app/` and `frontend/`.
> In a real company you would receive the app from the dev team and your job would start
> at "make this deployable". That is exactly the situation here.
>
> Your job in this phase: **run it, break it, understand it well enough to explain it.**

---

## ⚡ FASTEST PATH (5 minutes) — Docker Compose

Use this first. If it works, the app is fine and you can move on to Phase 3.
(You still need the "slow path" further down once, to understand what you're deploying.)

```bash
cd project-1-platform
docker compose up --build -d
docker compose ps
```

**Expected `docker compose ps`:**
```
NAME                 STATUS          PORTS
project-1-platform-db-1          Up (healthy)   0.0.0.0:5432->5432/tcp
project-1-platform-api-1         Up (healthy)   0.0.0.0:8000->8000/tcp
project-1-platform-frontend-1    Up             0.0.0.0:8080->80/tcp
```

**Open → http://localhost:8080**

Type a title, click **Add note**. You should see:
- the note appear in the list
- at the bottom: `served by pod <container-id> · version local`

**Now prove the data is really in Postgres (not in the browser):**
```bash
docker compose exec db psql -U notes -d notes -c "SELECT * FROM notes;"
```
You should see your row. ✅

**Stop it:**
```bash
docker compose down            # keeps data
docker compose down -v         # deletes data too
```

---

## 🐢 SLOW PATH (30 minutes, do this once) — understand what you're running

### Step 1 — Postgres only, in Docker

```bash
docker run -d --name pg \
  -e POSTGRES_USER=notes \
  -e POSTGRES_PASSWORD=notes \
  -e POSTGRES_DB=notes \
  -p 5432:5432 \
  postgres:16-alpine

docker ps                  # 'pg' should be Up
```

### Step 2 — Run the API on your machine

**Windows (PowerShell):**
```powershell
cd project-1-platform\app
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

$env:DATABASE_URL="postgresql+psycopg2://notes:notes@localhost:5432/notes"
uvicorn main:app --reload --port 8000
```

**macOS / Linux:**
```bash
cd project-1-platform/app
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export DATABASE_URL="postgresql+psycopg2://notes:notes@localhost:5432/notes"
uvicorn main:app --reload --port 8000
```

**Expected log output:**
```
INFO  notes-api.db  database is reachable (attempt 1)
INFO  notes-api.db  schema ready
INFO  notes-api      Notes API version=dev pod=<your-hostname> is ready
INFO:     Uvicorn running on http://127.0.0.1:8000
```

### Step 3 — Test the endpoints (new terminal)

```bash
curl http://localhost:8000/healthz
# {"status":"ok","version":"dev"}

curl http://localhost:8000/ready
# {"status":"ready","database":"ok"}

curl -X POST http://localhost:8000/api/notes \
  -H "Content-Type: application/json" \
  -d "{\"title\":\"My first note\",\"body\":\"it works\"}"
# {"id":1,"title":"My first note","body":"it works","created_at":"..."}

curl http://localhost:8000/api/notes
# [{"id":1,...}]
```

**Windows PowerShell note:** `curl` is an alias for `Invoke-WebRequest` and behaves
differently. Use `curl.exe` explicitly, or use **http://localhost:8000/docs** in a browser
(FastAPI gives you a free interactive UI — try POST from there).

### Step 4 — Read the code (15 minutes, no typing)

| File | What to look at | Why it matters later |
|------|-----------------|----------------------|
| `app/main.py` | `/healthz` vs `/ready` | These become Kubernetes probes in Phase 3 |
| `app/main.py` | `SKIP_DB` in the lifespan | Proves you understand test isolation |
| `app/db.py` | `wait_for_db()` retry loop | Prevents CrashLoopBackOff in Kubernetes |
| `app/db.py` | `pool_pre_ping=True` | Handles dropped connections in the cloud |
| `app/Dockerfile` | stage 1 vs stage 2, `USER app` | Image size + security talking points |

**You must be able to answer these out loud:**
1. Why doesn't `/healthz` touch the database?
2. What happens if Postgres is down when the API starts?
3. Where does the DB password come from? Is it in the code?
4. Why is there a `USER app` line in the Dockerfile?

### Step 5 — Break it on purpose (the important part)

| Experiment | Command | What you should see | Why it matters |
|-----------|---------|---------------------|----------------|
| DB goes down | `docker stop pg` | `curl /ready` → **503**, but `curl /healthz` → **200** | In K8s the pod loses traffic but is NOT restarted |
| DB comes back | `docker start pg`, wait 5s | `/ready` → 200 again | Recovery works |
| Wrong password | restart API with `...notes:WRONGPASS@...` | retry loop in logs, then a clear error | You'll see this in K8s if a Secret is wrong |
| Bad input | `POST` with `{"title":""}` | **422** from pydantic | Input validation is free |
| Kill the API mid-request | `Ctrl+C` then restart | data still in Postgres | Stateless app design |

**Write down what you observed.** These become the "Problems I hit" section of your README,
which is the part interviewers trust most.

---

## 🔨 PHASE 2 — Dockerize properly

### Step 6 — Build and measure ⭐

```bash
docker build -t notes-api:v1 ./app
docker build -t notes-web:v1 ./frontend

docker images | grep notes-
```

**📌 RECORD THIS NUMBER — it is your first resume metric:**
```
notes-api   v1   ______ MB
notes-web   v1   ______ MB
```

Why is `notes-api` that size?
```bash
docker history notes-api:v1
```
Look for the big layers: the base image, and the Python packages.

### Step 7 — Prove it doesn't run as root

```bash
docker run --rm notes-api:v1 whoami
# expected: app      (if it says root, your Dockerfile is wrong)
```

### Step 8 — Check the image has no junk

```bash
docker run --rm notes-api:v1 ls -la /app
# should NOT contain: tests/, __pycache__, .git, .venv
```

### Step 9 — The compose experiments

| Experiment | Command | What it teaches |
|-----------|---------|-----------------|
| Restart one tier | `docker compose restart api` | services are independent |
| Stop the DB | `docker compose stop db` → check API logs | retry logic in action |
| Data persistence | `docker compose down` then `up` | named volume keeps data |
| Real wipe | `docker compose down -v` | volume deleted = data gone |
| Inspect a container | `docker compose exec api sh` | how you debug inside containers |

`down` vs `down -v` is **exactly** the same idea as a Kubernetes PVC. Remember this
comparison — it's the fastest way to understand persistent volumes in Phase 3.

---

## 🎯 Phase 1–2 done checklist

- [ ] `docker compose up --build -d` works, app usable at localhost:8080
- [ ] A note created in the UI appears in `psql`
- [ ] `uvicorn` ran locally at least once (slow path done)
- [ ] `SKIP_DB=1 pytest -q` → **5 passed**
- [ ] Image size recorded: ______ MB
- [ ] `docker run --rm notes-api:v1 whoami` → `app`
- [ ] You can explain `/healthz` vs `/ready` in 30 seconds
- [ ] You stopped the DB and watched the retry loop
- [ ] Everything committed to GitHub
- [ ] **AWS budget alarm created** ⚠️

---

## 🆘 Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| `port is already allocated` | old container still running | `docker ps -a`, then `docker rm -f <name>` |
| `api` keeps restarting | DB not ready / bad URL | `docker compose logs api` — read the retry lines |
| `ModuleNotFoundError: psycopg2` | wrong venv active | `which python` / `where python`, re-activate |
| `connection refused` :5432 | Postgres not up | `docker ps`, wait for `healthy` |
| Build takes forever | first pip install | normal, 1–3 min |
| Windows: `python` not found | not on PATH | use `py -3` or reinstall with "Add to PATH" |
| Windows: very slow builds | Docker outside WSL2 home | move the project into the WSL2 filesystem |
| `curl` acts weird on Windows | PowerShell alias | use `curl.exe` or the `/docs` UI |

---

## 💡 Why you should use this app instead of cloning a random repo

You *could* clone an open-source app (some people use Online Boutique, or
`django-notes-app`). Trade-offs:

| | This app (provided) | Random GitHub app |
|---|---|---|
| Time to understand | **15 min** (2 files, 280 lines) | 1–3 days |
| Has `/healthz` + `/ready` | ✅ purpose-built for probes | ❌ usually missing |
| Has `/metrics` | ✅ ready for Project 3 | ❌ you'd add it yourself |
| Multi-stage Dockerfile + non-root | ✅ | ❌ usually naive |
| Retry logic for DB boot order | ✅ | ❌ usually crashes in K8s |
| Risk of breaking | low | high (unknown dependencies) |
| Interview story | "I hardened the app image and added health checks" | "I deployed someone's app" |

**The honest framing for interviews** (this is 100% acceptable in the industry):
> "I used a small application as the workload. My work was the platform around it —
> containerization and image hardening, Kubernetes manifests with proper probes and
> resource limits, Terraform for the EKS infrastructure, and the CI/CD pipeline."

That is exactly what a platform/DevOps engineer does. You are not expected to be a
full-stack developer for this role.
