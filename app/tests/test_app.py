"""
Smoke tests. Run with:  SKIP_DB=1 pytest -v
Credentials and DB are not needed — we test the HTTP contract only.
"""
import os

os.environ["SKIP_DB"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from main import app  # noqa: E402

client = TestClient(app)


def test_healthz():
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_ready_ok_when_db_skipped():
    r = client.get("/ready")
    assert r.status_code == 200


def test_info_returns_pod_and_version():
    body = client.get("/api/info").json()
    assert "version" in body and "pod" in body


def test_create_note_validation_rejects_empty_title():
    r = client.post("/api/notes", json={"title": ""})
    assert r.status_code == 422  # pydantic validation


def test_metrics_exposes_prometheus_format():
    r = client.get("/metrics")
    assert r.status_code == 200
    assert b"http_requests_total" in r.content
