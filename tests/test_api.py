"""Tests for the FastAPI endpoints."""

import pytest
from fastapi.testclient import TestClient

from backend.app.models import init_db, Base, engine, SessionLocal
from backend.app.simulator import seed_pipelines


@pytest.fixture(autouse=True)
def setup_db():
    """Create a fresh database for each test."""
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = SessionLocal()
    seed_pipelines(db)
    db.close()
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture()
def client():
    # Import here so the lifespan doesn't fire the background threads
    from backend.app.main import app
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"


def test_list_pipelines(client):
    r = client.get("/pipelines")
    assert r.status_code == 200
    data = r.json()
    assert len(data) >= 20
    assert all("id" in p for p in data)


def test_get_single_pipeline(client):
    r = client.get("/pipelines/crm_salesforce_sync")
    assert r.status_code == 200
    assert r.json()["name"] == "CRM Salesforce Sync"


def test_get_pipeline_not_found(client):
    r = client.get("/pipelines/nonexistent")
    assert r.status_code == 404


def test_pipeline_history(client):
    r = client.get("/pipelines/crm_salesforce_sync/history")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_sla_report(client):
    r = client.get("/sla/report", params={"days": 7})
    assert r.status_code == 200
    data = r.json()
    assert "overall_compliance_pct" in data
    assert "pipelines" in data


def test_quality_metrics(client):
    r = client.get("/quality")
    assert r.status_code == 200


def test_alerts(client):
    r = client.get("/alerts")
    assert r.status_code == 200


def test_alerts_filter_severity(client):
    r = client.get("/alerts", params={"severity": "critical"})
    assert r.status_code == 200


def test_healing_summary(client):
    r = client.get("/healing/summary")
    assert r.status_code == 200
    data = r.json()
    assert "success_rate" in data


def test_retry_not_found(client):
    r = client.post("/pipelines/nonexistent/retry")
    assert r.status_code == 404


def test_retry_non_failed(client):
    r = client.post("/pipelines/crm_salesforce_sync/retry")
    assert r.status_code == 200
    assert r.json()["success"] is True
