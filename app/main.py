"""
Notes API — the "application tier" of the 3-tier demo.

Endpoint map (memorize this, you will explain it in interviews):

  GET    /healthz        liveness  -> "is the process alive?"        (must NOT touch the DB)
  GET    /ready          readiness -> "can I serve traffic?"         (checks the DB)
  GET    /metrics        Prometheus metrics (used again in Project 3)
  GET    /api/notes      list all notes
  POST   /api/notes      create a note        {"title": "...", "body": "..."}
  DELETE /api/notes/{id} delete a note
  GET    /api/info       which pod/version served this request (great for demos)

Why liveness and readiness are different (classic interview question):
  - liveness  failing -> Kubernetes RESTARTS the container. Use it only for "the process
                         is deadlocked / stuck". If it touched the DB, a DB outage would
                         restart every API pod for no reason.
  - readiness failing -> Kubernetes REMOVES the pod from the Service (no traffic) but does
                         NOT restart it. Perfect for "DB is briefly unreachable".
"""

import logging
import os
import socket
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field

import db

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("notes-api")

APP_VERSION = os.getenv("APP_VERSION", "dev")
POD_NAME = os.getenv("POD_NAME", socket.gethostname())  # injected by Kubernetes later


# ---------------------------------------------------------------------------
# Metrics — even in Project 1, exposing these makes Project 3 (observability)
# almost free later.
# ---------------------------------------------------------------------------
REQUESTS = Counter(
    "http_requests_total", "Total HTTP requests", ["method", "path", "status"]
)
LATENCY = Histogram(
    "http_request_duration_seconds", "HTTP request latency", ["path"]
)


class NoteIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(default="", max_length=5000)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """
    Startup / shutdown hook (the modern replacement for @app.on_event).

    On startup we wait for the database, then make sure the table exists.
    SKIP_DB=1 lets unit tests run without Postgres.
    """
    if os.getenv("SKIP_DB") == "1":
        log.warning("SKIP_DB=1 -> not connecting to the database (test mode)")
    else:
        db.wait_for_db()
        db.init_schema()
        log.info("Notes API version=%s pod=%s is ready", APP_VERSION, POD_NAME)
    yield
    log.info("shutting down")


app = FastAPI(title="Notes API", version=APP_VERSION, lifespan=lifespan)

# Wide-open CORS is fine for a demo. In a real app you would restrict the origin.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def instrument(request: Request, call_next):
    """Time every request and count it by status code."""
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - start
    path = request.url.path
    # Do not count /metrics scrapes, they would pollute the numbers
    if path != "/metrics":
        REQUESTS.labels(request.method, path, response.status_code).inc()
        LATENCY.labels(path).observe(elapsed)
    return response


# ---------------------------------------------------------------------------
# Health endpoints
# ---------------------------------------------------------------------------
@app.get("/healthz")
def healthz():
    """Liveness: answer without touching any dependency."""
    return {"status": "ok", "version": APP_VERSION}


@app.get("/ready")
def ready(response: Response):
    """Readiness: only say yes if the DB answers."""
    if os.getenv("SKIP_DB") == "1":
        return {"status": "ready", "database": "skipped"}
    if not db.ping():
        response.status_code = 503
        return {"status": "not-ready", "database": "unreachable"}
    return {"status": "ready", "database": "ok"}


@app.get("/api/info")
def info():
    """Which pod served you? Handy to prove load balancing / rolling updates."""
    return {"version": APP_VERSION, "pod": POD_NAME}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# ---------------------------------------------------------------------------
# Business endpoints
# ---------------------------------------------------------------------------
@app.get("/api/notes")
def list_notes():
    return db.list_notes()


@app.post("/api/notes", status_code=201)
def create_note(note: NoteIn):
    try:
        return db.create_note(note.title, note.body)
    except Exception as exc:  # keep the API alive, log the detail
        log.exception("failed to create note")
        raise HTTPException(status_code=500, detail="could not create note") from exc


@app.delete("/api/notes/{note_id}", status_code=204)
def delete_note(note_id: int):
    if not db.delete_note(note_id):
        raise HTTPException(status_code=404, detail="note not found")
    return Response(status_code=204)
