"""FastAPI application — the API layer for the health monitor."""

from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func
from sqlalchemy.orm import Session

from .config import HEALING_CHECK_INTERVAL_SECONDS, SIMULATOR_INTERVAL_SECONDS
from .healing import attempt_healing, start_healing_thread
from .models import (
    Alert,
    HealingEvent,
    Pipeline,
    PipelineRun,
    QualityMetric,
    SLARecord,
    init_db,
    get_db,
)
from .simulator import start_simulator_thread


# ---------------------------------------------------------------------------
# Lifespan — start background threads
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    sim_thread, sim_stop = start_simulator_thread(SIMULATOR_INTERVAL_SECONDS)
    heal_thread, heal_stop = start_healing_thread(HEALING_CHECK_INTERVAL_SECONDS)
    yield
    sim_stop.set()
    heal_stop.set()


app = FastAPI(
    title="Data Platform Health Monitor",
    description="Real-time monitoring API for data pipeline health, SLA compliance, and data quality",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Pydantic response schemas
# ---------------------------------------------------------------------------

class PipelineResponse(BaseModel):
    id: str
    name: str
    source_system: str
    target_system: str
    schedule: str
    owner: str
    status: str
    last_run: datetime | None
    duration_seconds: float
    rows_processed: int
    freshness_hours: float
    sla_target_minutes: int
    quality_score: float
    auto_heal_enabled: bool
    model_config = ConfigDict(from_attributes=True)


class RunHistoryResponse(BaseModel):
    id: int
    pipeline_id: str
    status: str
    started_at: datetime
    finished_at: datetime | None
    duration_seconds: float
    rows_processed: int
    error_message: str | None
    is_retry: bool
    model_config = ConfigDict(from_attributes=True)


class SLAPipelineSummary(BaseModel):
    pipeline_id: str
    pipeline_name: str
    total_runs: int
    met_count: int
    missed_count: int
    compliance_pct: float
    sla_target_minutes: int


class SLAReportResponse(BaseModel):
    overall_compliance_pct: float
    total_runs: int
    total_met: int
    total_missed: int
    pipelines: list[SLAPipelineSummary]


class QualityResponse(BaseModel):
    pipeline_id: str
    pipeline_name: str
    recorded_at: datetime
    completeness: float
    accuracy: float
    freshness: float
    consistency: float
    overall_score: float


class AlertResponse(BaseModel):
    id: int
    pipeline_id: str
    severity: str
    alert_type: str
    message: str
    created_at: datetime
    acknowledged: bool
    model_config = ConfigDict(from_attributes=True)


class HealingEventResponse(BaseModel):
    id: int
    pipeline_id: str
    failure_type: str
    action_taken: str
    attempt_number: int
    success: bool
    started_at: datetime
    finished_at: datetime | None
    details: str | None
    model_config = ConfigDict(from_attributes=True)


class HealingSummaryResponse(BaseModel):
    total_events: int
    total_successes: int
    total_failures: int
    success_rate: float
    pipelines_auto_heal_enabled: int
    pipelines_needing_manual: int
    recent_events: list[HealingEventResponse]


class RetryResponse(BaseModel):
    pipeline_id: str
    message: str
    success: bool


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/pipelines", response_model=list[PipelineResponse])
def list_pipelines(db: Session = Depends(get_db)):
    return db.query(Pipeline).order_by(Pipeline.name).all()


@app.get("/pipelines/{pipeline_id}", response_model=PipelineResponse)
def get_pipeline(pipeline_id: str, db: Session = Depends(get_db)):
    pipe = db.query(Pipeline).filter(Pipeline.id == pipeline_id).first()
    if not pipe:
        raise HTTPException(404, "Pipeline not found")
    return pipe


@app.get("/pipelines/{pipeline_id}/history", response_model=list[RunHistoryResponse])
def get_pipeline_history(
    pipeline_id: str,
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
):
    pipe = db.query(Pipeline).filter(Pipeline.id == pipeline_id).first()
    if not pipe:
        raise HTTPException(404, "Pipeline not found")
    runs = (
        db.query(PipelineRun)
        .filter(PipelineRun.pipeline_id == pipeline_id)
        .order_by(PipelineRun.id.desc())
        .limit(limit)
        .all()
    )
    return runs


@app.get("/sla/report", response_model=SLAReportResponse)
def sla_report(
    days: int = Query(7, ge=1, le=30),
    db: Session = Depends(get_db),
):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    records = db.query(SLARecord).filter(SLARecord.date >= since).all()

    per_pipeline: dict[str, dict] = {}
    for r in records:
        bucket = per_pipeline.setdefault(r.pipeline_id, {"met": 0, "missed": 0, "sla": r.sla_target_minutes})
        if r.met:
            bucket["met"] += 1
        else:
            bucket["missed"] += 1

    pipe_names = {p.id: p.name for p in db.query(Pipeline).all()}

    summaries = []
    total_met = total_missed = 0
    for pid, data in sorted(per_pipeline.items()):
        total = data["met"] + data["missed"]
        pct = round(data["met"] / total * 100, 1) if total else 0.0
        summaries.append(SLAPipelineSummary(
            pipeline_id=pid,
            pipeline_name=pipe_names.get(pid, pid),
            total_runs=total,
            met_count=data["met"],
            missed_count=data["missed"],
            compliance_pct=pct,
            sla_target_minutes=data["sla"],
        ))
        total_met += data["met"]
        total_missed += data["missed"]

    grand_total = total_met + total_missed
    overall_pct = round(total_met / grand_total * 100, 1) if grand_total else 0.0

    return SLAReportResponse(
        overall_compliance_pct=overall_pct,
        total_runs=grand_total,
        total_met=total_met,
        total_missed=total_missed,
        pipelines=summaries,
    )


@app.get("/quality", response_model=list[QualityResponse])
def quality_metrics(
    days: int = Query(7, ge=1, le=30),
    db: Session = Depends(get_db),
):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    pipe_names = {p.id: p.name for p in db.query(Pipeline).all()}

    # Latest quality metric per pipeline
    subq = (
        db.query(
            QualityMetric.pipeline_id,
            func.max(QualityMetric.id).label("max_id"),
        )
        .filter(QualityMetric.recorded_at >= since)
        .group_by(QualityMetric.pipeline_id)
        .subquery()
    )
    rows = (
        db.query(QualityMetric)
        .join(subq, QualityMetric.id == subq.c.max_id)
        .all()
    )
    return [
        QualityResponse(
            pipeline_id=r.pipeline_id,
            pipeline_name=pipe_names.get(r.pipeline_id, r.pipeline_id),
            recorded_at=r.recorded_at,
            completeness=r.completeness,
            accuracy=r.accuracy,
            freshness=r.freshness,
            consistency=r.consistency,
            overall_score=r.overall_score,
        )
        for r in sorted(rows, key=lambda x: x.pipeline_id)
    ]


@app.get("/quality/{pipeline_id}/history", response_model=list[QualityResponse])
def quality_history(
    pipeline_id: str,
    days: int = Query(7, ge=1, le=30),
    db: Session = Depends(get_db),
):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    pipe = db.query(Pipeline).filter(Pipeline.id == pipeline_id).first()
    if not pipe:
        raise HTTPException(404, "Pipeline not found")

    rows = (
        db.query(QualityMetric)
        .filter(QualityMetric.pipeline_id == pipeline_id, QualityMetric.recorded_at >= since)
        .order_by(QualityMetric.recorded_at)
        .all()
    )
    return [
        QualityResponse(
            pipeline_id=r.pipeline_id,
            pipeline_name=pipe.name,
            recorded_at=r.recorded_at,
            completeness=r.completeness,
            accuracy=r.accuracy,
            freshness=r.freshness,
            consistency=r.consistency,
            overall_score=r.overall_score,
        )
        for r in rows
    ]


@app.get("/alerts", response_model=list[AlertResponse])
def list_alerts(
    limit: int = Query(100, ge=1, le=500),
    severity: str | None = None,
    db: Session = Depends(get_db),
):
    q = db.query(Alert)
    if severity:
        q = q.filter(Alert.severity == severity)
    return q.order_by(Alert.id.desc()).limit(limit).all()


@app.post("/alerts/{alert_id}/acknowledge")
def acknowledge_alert(alert_id: int, db: Session = Depends(get_db)):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(404, "Alert not found")
    alert.acknowledged = True
    db.commit()
    return {"status": "acknowledged"}


@app.get("/healing/summary", response_model=HealingSummaryResponse)
def healing_summary(db: Session = Depends(get_db)):
    events = db.query(HealingEvent).all()
    total = len(events)
    successes = sum(1 for e in events if e.success)
    failures = total - successes

    auto_heal_count = db.query(Pipeline).filter(Pipeline.auto_heal_enabled.is_(True)).count()

    needs_manual = (
        db.query(Pipeline)
        .filter(Pipeline.status == "failed", Pipeline.auto_heal_enabled.is_(False))
        .count()
    )
    # Also count pipelines that failed and healing was exhausted
    exhausted_ids = {
        a.pipeline_id
        for a in db.query(Alert)
        .filter(Alert.alert_type.in_(["healing_exhausted", "quarantine_schema_drift", "quarantine_data_corruption"]))
        .filter(Alert.acknowledged.is_(False))
        .all()
    }
    needs_manual += len(exhausted_ids)

    recent = (
        db.query(HealingEvent)
        .order_by(HealingEvent.id.desc())
        .limit(20)
        .all()
    )

    return HealingSummaryResponse(
        total_events=total,
        total_successes=successes,
        total_failures=failures,
        success_rate=round(successes / total * 100, 1) if total else 0.0,
        pipelines_auto_heal_enabled=auto_heal_count,
        pipelines_needing_manual=needs_manual,
        recent_events=recent,
    )


@app.post("/pipelines/{pipeline_id}/retry", response_model=RetryResponse)
def retry_pipeline(pipeline_id: str, db: Session = Depends(get_db)):
    pipe = db.query(Pipeline).filter(Pipeline.id == pipeline_id).first()
    if not pipe:
        raise HTTPException(404, "Pipeline not found")

    last_run = (
        db.query(PipelineRun)
        .filter(PipelineRun.pipeline_id == pipeline_id)
        .order_by(PipelineRun.id.desc())
        .first()
    )
    if not last_run or last_run.status != "failed":
        return RetryResponse(
            pipeline_id=pipeline_id,
            message="Pipeline is not in failed state — no retry needed",
            success=True,
        )

    healed = attempt_healing(db, pipe, last_run)
    if healed:
        return RetryResponse(
            pipeline_id=pipeline_id,
            message="Manual retry succeeded — pipeline recovered",
            success=True,
        )
    return RetryResponse(
        pipeline_id=pipeline_id,
        message="Manual retry failed — pipeline still requires attention",
        success=False,
    )


@app.get("/health")
def health_check():
    return {"status": "healthy", "timestamp": datetime.now(timezone.utc).isoformat()}
