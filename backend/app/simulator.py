"""Mock data pipeline simulator — generates realistic pipeline metrics."""

import random
import threading
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from .models import (
    Alert,
    Pipeline,
    PipelineRun,
    QualityMetric,
    SLARecord,
    SessionLocal,
    init_db,
)
from .pipelines import PIPELINE_DEFINITIONS

_FAILURE_TYPES = [
    "source_timeout",
    "schema_drift",
    "resource_exhaustion",
    "network_error",
    "auth_expired",
    "data_corruption",
    "dependency_failure",
]

_FAILURE_MESSAGES = {
    "source_timeout": "Connection to source system timed out after 30s",
    "schema_drift": "Column 'revenue_usd' not found — schema change detected",
    "resource_exhaustion": "Out of memory: requested 8GB, available 2GB",
    "network_error": "DNS resolution failed for source endpoint",
    "auth_expired": "OAuth token expired for service account",
    "data_corruption": "Checksum mismatch on partition 2024-Q4",
    "dependency_failure": "Upstream pipeline 'customer_360_build' has not completed",
}


def seed_pipelines(db: Session) -> None:
    """Insert pipeline definitions if not already present."""
    existing = {p.id for p in db.query(Pipeline.id).all()}
    for defn in PIPELINE_DEFINITIONS:
        if defn["id"] not in existing:
            db.add(Pipeline(**defn, status="idle"))
    db.commit()


def _seed_historical_data(db: Session) -> None:
    """Generate 7 days of historical runs, SLA records, and quality metrics."""
    if db.query(PipelineRun).first() is not None:
        return

    now = datetime.now(timezone.utc)
    pipelines = db.query(Pipeline).all()

    for pipe in pipelines:
        for day_offset in range(7, 0, -1):
            day = now - timedelta(days=day_offset)
            runs_per_day = {"real_time": 96, "every_15_min": 48, "every_30_min": 24, "hourly": 12, "daily": 1}
            n_runs = runs_per_day.get(pipe.schedule, 1)

            for run_idx in range(n_runs):
                started = day + timedelta(hours=(24 / n_runs) * run_idx)
                failed = random.random() < 0.08
                duration = random.uniform(
                    pipe.sla_target_minutes * 0.2,
                    pipe.sla_target_minutes * (2.0 if failed else 1.1),
                ) * 60

                run = PipelineRun(
                    pipeline_id=pipe.id,
                    status="failed" if failed else "success",
                    started_at=started,
                    finished_at=started + timedelta(seconds=duration),
                    duration_seconds=duration,
                    rows_processed=0 if failed else random.randint(1000, 5_000_000),
                    error_message=random.choice(list(_FAILURE_MESSAGES.values())) if failed else None,
                    is_retry=False,
                )
                db.add(run)

                actual_min = duration / 60
                met = actual_min <= pipe.sla_target_minutes
                db.add(SLARecord(
                    pipeline_id=pipe.id,
                    date=started,
                    sla_target_minutes=pipe.sla_target_minutes,
                    actual_duration_minutes=round(actual_min, 2),
                    met=met,
                ))

            comp = round(random.uniform(92, 100), 1)
            acc = round(random.uniform(90, 100), 1)
            fresh = round(random.uniform(85, 100), 1)
            cons = round(random.uniform(88, 100), 1)
            overall = round((comp + acc + fresh + cons) / 4, 1)
            db.add(QualityMetric(
                pipeline_id=pipe.id,
                recorded_at=day,
                completeness=comp,
                accuracy=acc,
                freshness=fresh,
                consistency=cons,
                overall_score=overall,
            ))

    db.commit()


def simulate_tick(db: Session) -> None:
    """Run one simulation tick — pick some pipelines to execute."""
    pipelines = db.query(Pipeline).all()
    now = datetime.now(timezone.utc)

    candidates = random.sample(pipelines, k=random.randint(3, 8))

    for pipe in candidates:
        roll = random.random()
        if roll < 0.10:
            status = "failed"
            failure_type = random.choice(_FAILURE_TYPES)
            error_msg = _FAILURE_MESSAGES[failure_type]
        elif roll < 0.20:
            status = "warning"
            failure_type = None
            error_msg = None
        else:
            status = "success"
            failure_type = None
            error_msg = None

        duration = random.uniform(
            pipe.sla_target_minutes * 0.1,
            pipe.sla_target_minutes * (2.5 if status == "failed" else 1.2),
        ) * 60
        rows = 0 if status == "failed" else random.randint(500, 5_000_000)

        started = now - timedelta(seconds=duration)
        pipe.status = status
        pipe.last_run = now
        pipe.duration_seconds = round(duration, 2)
        pipe.rows_processed = rows
        pipe.freshness_hours = round(random.uniform(0.1, 24.0), 2)

        run = PipelineRun(
            pipeline_id=pipe.id,
            status=status,
            started_at=started,
            finished_at=now,
            duration_seconds=round(duration, 2),
            rows_processed=rows,
            error_message=error_msg,
            is_retry=False,
        )
        db.add(run)

        actual_min = duration / 60
        met = actual_min <= pipe.sla_target_minutes
        db.add(SLARecord(
            pipeline_id=pipe.id,
            date=now,
            sla_target_minutes=pipe.sla_target_minutes,
            actual_duration_minutes=round(actual_min, 2),
            met=met,
        ))

        comp = round(random.uniform(88, 100), 1)
        acc = round(random.uniform(85, 100), 1)
        fresh = round(random.uniform(80, 100), 1)
        cons = round(random.uniform(85, 100), 1)
        overall = round((comp + acc + fresh + cons) / 4, 1)
        pipe.quality_score = overall
        db.add(QualityMetric(
            pipeline_id=pipe.id,
            recorded_at=now,
            completeness=comp,
            accuracy=acc,
            freshness=fresh,
            consistency=cons,
            overall_score=overall,
        ))

        if status == "failed":
            severity = "critical"
            db.add(Alert(
                pipeline_id=pipe.id,
                severity=severity,
                alert_type=failure_type or "unknown",
                message=f"Pipeline '{pipe.name}' failed: {error_msg}",
                created_at=now,
            ))
        elif status == "warning":
            db.add(Alert(
                pipeline_id=pipe.id,
                severity="warning",
                alert_type="slow_execution",
                message=f"Pipeline '{pipe.name}' completed but took {actual_min:.1f}min (SLA: {pipe.sla_target_minutes}min)",
                created_at=now,
            ))

    db.commit()


def run_simulator_loop(interval: int = 5, stop_event: threading.Event | None = None) -> None:
    """Blocking loop that ticks the simulator every *interval* seconds."""
    init_db()
    db = SessionLocal()
    seed_pipelines(db)
    _seed_historical_data(db)
    db.close()

    while True:
        if stop_event and stop_event.is_set():
            break
        db = SessionLocal()
        try:
            simulate_tick(db)
        finally:
            db.close()
        time.sleep(interval)


def start_simulator_thread(interval: int = 5) -> tuple[threading.Thread, threading.Event]:
    """Start the simulator in a background daemon thread."""
    stop = threading.Event()
    t = threading.Thread(target=run_simulator_loop, args=(interval, stop), daemon=True)
    t.start()
    return t, stop
