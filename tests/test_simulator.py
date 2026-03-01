"""Tests for the pipeline simulator and healing logic."""

import pytest

from backend.app.models import (
    Base, Pipeline, PipelineRun, Alert, HealingEvent,
    engine, SessionLocal, init_db,
)
from backend.app.simulator import seed_pipelines, simulate_tick
from backend.app.healing import attempt_healing, _detect_failure_type, healing_check


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = SessionLocal()
    seed_pipelines(db)
    db.close()
    yield
    Base.metadata.drop_all(engine)


def test_seed_creates_pipelines():
    db = SessionLocal()
    count = db.query(Pipeline).count()
    db.close()
    assert count >= 20


def test_seed_is_idempotent():
    db = SessionLocal()
    seed_pipelines(db)
    seed_pipelines(db)
    count = db.query(Pipeline).count()
    db.close()
    assert count >= 20


def test_simulate_tick_creates_runs():
    db = SessionLocal()
    simulate_tick(db)
    runs = db.query(PipelineRun).count()
    db.close()
    assert runs >= 1


def test_detect_failure_type():
    assert _detect_failure_type("Connection timed out after 30s") == "source_timeout"
    assert _detect_failure_type("Column 'revenue_usd' not found") == "schema_drift"
    assert _detect_failure_type("Out of memory") == "resource_exhaustion"
    assert _detect_failure_type("DNS resolution failed") == "network_error"
    assert _detect_failure_type("OAuth token expired") == "auth_expired"
    assert _detect_failure_type("Checksum mismatch") == "data_corruption"
    assert _detect_failure_type("Upstream pipeline has not completed") == "dependency_failure"
    assert _detect_failure_type("Something else") == "unknown"
    assert _detect_failure_type(None) == "unknown"


def test_healing_creates_events():
    db = SessionLocal()
    pipe = db.query(Pipeline).first()

    from datetime import datetime, timezone
    run = PipelineRun(
        pipeline_id=pipe.id,
        status="failed",
        started_at=datetime.now(timezone.utc),
        finished_at=datetime.now(timezone.utc),
        duration_seconds=120,
        rows_processed=0,
        error_message="Connection to source system timed out after 30s",
        is_retry=False,
    )
    db.add(run)
    pipe.status = "failed"
    db.commit()

    attempt_healing(db, pipe, run)
    events = db.query(HealingEvent).filter(HealingEvent.pipeline_id == pipe.id).all()
    assert len(events) >= 1
    db.close()


def test_healing_check_runs():
    db = SessionLocal()
    # Should not error even with no failed pipelines
    healing_check(db)
    db.close()
