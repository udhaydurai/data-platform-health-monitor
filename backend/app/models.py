from datetime import datetime, timezone


def _utcnow():
    return datetime.now(timezone.utc)

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import SYNC_DATABASE_URL


class Base(DeclarativeBase):
    pass


class Pipeline(Base):
    __tablename__ = "pipelines"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    source_system = Column(String, nullable=False)
    target_system = Column(String, default="data_warehouse")
    schedule = Column(String, default="daily")
    owner = Column(String, default="data_engineering")
    status = Column(String, default="idle")  # running, success, failed, warning, idle
    last_run = Column(DateTime, nullable=True)
    duration_seconds = Column(Float, default=0.0)
    rows_processed = Column(Integer, default=0)
    freshness_hours = Column(Float, default=0.0)
    sla_target_minutes = Column(Integer, default=60)
    quality_score = Column(Float, default=100.0)
    auto_heal_enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, default=_utcnow)


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    pipeline_id = Column(String, nullable=False, index=True)
    status = Column(String, nullable=False)
    started_at = Column(DateTime, nullable=False)
    finished_at = Column(DateTime, nullable=True)
    duration_seconds = Column(Float, default=0.0)
    rows_processed = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    is_retry = Column(Boolean, default=False)


class QualityMetric(Base):
    __tablename__ = "quality_metrics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    pipeline_id = Column(String, nullable=False, index=True)
    recorded_at = Column(DateTime, default=_utcnow)
    completeness = Column(Float, default=100.0)
    accuracy = Column(Float, default=100.0)
    freshness = Column(Float, default=100.0)
    consistency = Column(Float, default=100.0)
    overall_score = Column(Float, default=100.0)


class SLARecord(Base):
    __tablename__ = "sla_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    pipeline_id = Column(String, nullable=False, index=True)
    date = Column(DateTime, nullable=False)
    sla_target_minutes = Column(Integer, nullable=False)
    actual_duration_minutes = Column(Float, nullable=False)
    met = Column(Boolean, nullable=False)


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    pipeline_id = Column(String, nullable=False, index=True)
    severity = Column(String, nullable=False)  # critical, warning, info
    alert_type = Column(String, nullable=False)
    message = Column(Text, nullable=False)
    created_at = Column(DateTime, default=_utcnow)
    acknowledged = Column(Boolean, default=False)


class HealingEvent(Base):
    __tablename__ = "healing_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    pipeline_id = Column(String, nullable=False, index=True)
    failure_type = Column(String, nullable=False)
    action_taken = Column(String, nullable=False)
    attempt_number = Column(Integer, default=1)
    success = Column(Boolean, default=False)
    started_at = Column(DateTime, default=_utcnow)
    finished_at = Column(DateTime, nullable=True)
    details = Column(Text, nullable=True)


engine = create_engine(SYNC_DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine)


def init_db():
    Base.metadata.create_all(engine)


def get_db() -> Session:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
