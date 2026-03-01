"""Self-healing pipeline logic with exponential backoff and auto-remediation."""

import random
import threading
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from .models import (
    Alert,
    HealingEvent,
    Pipeline,
    PipelineRun,
    QualityMetric,
    SLARecord,
    SessionLocal,
)

MAX_RETRIES = 3

REMEDIATION_RULES: dict[str, dict] = {
    "source_timeout": {
        "action": "retry_with_backoff",
        "max_retries": 3,
        "base_delay": 2,
        "success_rate": 0.75,
        "description": "Retry with exponential backoff (2s, 4s, 8s)",
    },
    "schema_drift": {
        "action": "quarantine_and_alert",
        "max_retries": 0,
        "base_delay": 0,
        "success_rate": 0.0,
        "description": "Quarantine affected data and alert data governance",
    },
    "resource_exhaustion": {
        "action": "retry_with_backoff",
        "max_retries": 2,
        "base_delay": 5,
        "success_rate": 0.60,
        "description": "Retry with extended backoff and reduced batch size",
    },
    "network_error": {
        "action": "retry_with_backoff",
        "max_retries": 3,
        "base_delay": 1,
        "success_rate": 0.85,
        "description": "Retry with short backoff",
    },
    "auth_expired": {
        "action": "refresh_and_retry",
        "max_retries": 1,
        "base_delay": 3,
        "success_rate": 0.90,
        "description": "Refresh credentials and retry once",
    },
    "data_corruption": {
        "action": "quarantine_and_alert",
        "max_retries": 0,
        "base_delay": 0,
        "success_rate": 0.0,
        "description": "Quarantine corrupted partition and alert",
    },
    "dependency_failure": {
        "action": "wait_and_retry",
        "max_retries": 3,
        "base_delay": 10,
        "success_rate": 0.70,
        "description": "Wait for upstream completion then retry",
    },
}


def _detect_failure_type(error_message: str | None) -> str:
    """Classify a failure from its error message."""
    if not error_message:
        return "unknown"
    msg = error_message.lower()
    if "timeout" in msg or "timed out" in msg:
        return "source_timeout"
    if "schema" in msg or "column" in msg:
        return "schema_drift"
    if "memory" in msg or "resource" in msg:
        return "resource_exhaustion"
    if "dns" in msg or "network" in msg:
        return "network_error"
    if "oauth" in msg or "token" in msg or "auth" in msg:
        return "auth_expired"
    if "checksum" in msg or "corrupt" in msg:
        return "data_corruption"
    if "upstream" in msg or "dependency" in msg:
        return "dependency_failure"
    return "unknown"


def attempt_healing(db: Session, pipeline: Pipeline, failed_run: PipelineRun) -> bool:
    """Try to heal a failed pipeline. Returns True if healed."""
    failure_type = _detect_failure_type(failed_run.error_message)
    rule = REMEDIATION_RULES.get(failure_type)

    if rule is None or rule["max_retries"] == 0:
        db.add(HealingEvent(
            pipeline_id=pipeline.id,
            failure_type=failure_type,
            action_taken=rule["action"] if rule else "manual_intervention",
            attempt_number=0,
            success=False,
            started_at=datetime.now(timezone.utc),
            finished_at=datetime.now(timezone.utc),
            details=rule["description"] if rule else "No auto-remediation rule — needs manual intervention",
        ))
        if rule and rule["action"] == "quarantine_and_alert":
            db.add(Alert(
                pipeline_id=pipeline.id,
                severity="critical",
                alert_type=f"quarantine_{failure_type}",
                message=f"[Self-Healing] Pipeline quarantined due to {failure_type}. Manual review required.",
                created_at=datetime.now(timezone.utc),
            ))
            pipeline.status = "warning"
        db.commit()
        return False

    max_retries = rule["max_retries"]
    base_delay = rule["base_delay"]
    success_rate = rule["success_rate"]

    for attempt in range(1, max_retries + 1):
        backoff = base_delay * (2 ** (attempt - 1))
        started = datetime.now(timezone.utc)

        healed = random.random() < success_rate

        now = datetime.now(timezone.utc)
        duration = random.uniform(
            pipeline.sla_target_minutes * 0.2,
            pipeline.sla_target_minutes * 0.8,
        ) * 60

        db.add(HealingEvent(
            pipeline_id=pipeline.id,
            failure_type=failure_type,
            action_taken=rule["action"],
            attempt_number=attempt,
            success=healed,
            started_at=started,
            finished_at=now,
            details=f"Backoff {backoff}s, attempt {attempt}/{max_retries}",
        ))

        if healed:
            rows = random.randint(500, 5_000_000)
            retry_run = PipelineRun(
                pipeline_id=pipeline.id,
                status="success",
                started_at=started,
                finished_at=now,
                duration_seconds=round(duration, 2),
                rows_processed=rows,
                is_retry=True,
            )
            db.add(retry_run)

            pipeline.status = "success"
            pipeline.last_run = now
            pipeline.duration_seconds = round(duration, 2)
            pipeline.rows_processed = rows

            actual_min = duration / 60
            db.add(SLARecord(
                pipeline_id=pipeline.id,
                date=now,
                sla_target_minutes=pipeline.sla_target_minutes,
                actual_duration_minutes=round(actual_min, 2),
                met=actual_min <= pipeline.sla_target_minutes,
            ))

            comp = round(random.uniform(92, 100), 1)
            acc = round(random.uniform(90, 100), 1)
            fresh = round(random.uniform(88, 100), 1)
            cons = round(random.uniform(90, 100), 1)
            overall = round((comp + acc + fresh + cons) / 4, 1)
            pipeline.quality_score = overall
            db.add(QualityMetric(
                pipeline_id=pipeline.id,
                recorded_at=now,
                completeness=comp,
                accuracy=acc,
                freshness=fresh,
                consistency=cons,
                overall_score=overall,
            ))

            db.add(Alert(
                pipeline_id=pipeline.id,
                severity="info",
                alert_type="auto_healed",
                message=f"[Self-Healing] Pipeline recovered via {rule['action']} on attempt {attempt}",
                created_at=now,
            ))
            db.commit()
            return True

    db.add(Alert(
        pipeline_id=pipeline.id,
        severity="critical",
        alert_type="healing_exhausted",
        message=f"[Self-Healing] All {max_retries} retries exhausted for {failure_type}. Manual intervention needed.",
        created_at=datetime.now(timezone.utc),
    ))
    pipeline.status = "failed"
    db.commit()
    return False


def healing_check(db: Session) -> None:
    """Scan for failed pipelines with auto-heal enabled and attempt recovery."""
    failed = (
        db.query(Pipeline)
        .filter(Pipeline.status == "failed", Pipeline.auto_heal_enabled.is_(True))
        .all()
    )
    for pipe in failed:
        last_run = (
            db.query(PipelineRun)
            .filter(PipelineRun.pipeline_id == pipe.id)
            .order_by(PipelineRun.id.desc())
            .first()
        )
        if last_run and last_run.status == "failed" and not last_run.is_retry:
            attempt_healing(db, pipe, last_run)


def run_healing_loop(interval: int = 10, stop_event: threading.Event | None = None) -> None:
    """Blocking loop that checks for healable pipelines."""
    while True:
        if stop_event and stop_event.is_set():
            break
        db = SessionLocal()
        try:
            healing_check(db)
        finally:
            db.close()
        time.sleep(interval)


def start_healing_thread(interval: int = 10) -> tuple[threading.Thread, threading.Event]:
    stop = threading.Event()
    t = threading.Thread(target=run_healing_loop, args=(interval, stop), daemon=True)
    t.start()
    return t, stop
