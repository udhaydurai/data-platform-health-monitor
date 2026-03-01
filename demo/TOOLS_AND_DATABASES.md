# Tools & Databases Used

## Database

| Component | Technology | Usage |
|-----------|-----------|-------|
| **SQLite** | Primary database | Stores all pipeline data — runs, SLA records, quality metrics, alerts, healing events. Created automatically at `data/platform_health.db` on startup. Zero-config, no external server needed. |
| **SQLAlchemy** | ORM layer | 6 tables: `pipelines`, `pipeline_runs`, `quality_metrics`, `sla_records`, `alerts`, `healing_events` |
| **aiosqlite** | Async driver | Declared in requirements for async SQLAlchemy support |

### Database Tables

```
pipelines            — 24 pipeline definitions with status, SLA targets, quality scores
pipeline_runs        — Every execution record (timestamp, duration, rows, errors)
quality_metrics      — Per-pipeline scores for completeness, accuracy, freshness, consistency
sla_records          — Per-run SLA met/missed tracking
alerts               — Critical, warning, and info alerts with severity and type
healing_events       — Every auto-recovery attempt with failure type, action, and outcome
```

---

## Tools & Frameworks

| Tool | Role | Why It Was Chosen |
|------|------|-------------------|
| **FastAPI** | REST API server (11 endpoints) | Async-ready, auto-generated Swagger docs, type-safe with Pydantic |
| **Uvicorn** | ASGI server that runs FastAPI | Industry standard for running FastAPI in production |
| **Streamlit** | Dashboard UI framework | Rapid prototyping for data-heavy dashboards, built-in auto-refresh |
| **Plotly** | Interactive charts (pie, bar, gauge, radar, line) | Rich interactivity, hover tooltips, works natively with Streamlit |
| **pandas** | DataFrame operations for aggregations in the dashboard | Standard for data manipulation and table display |
| **Pydantic** | Request/response validation in FastAPI | Automatic serialization, type checking, OpenAPI schema generation |
| **APScheduler** | Declared for scheduling support | Available for cron-style scheduling if needed |
| **pytest** | Test framework (18 tests) | Simple, powerful, async support via pytest-asyncio |
| **Docker + Compose** | Containerization (2-service setup: API + Dashboard) | Reproducible deployment, one-command startup |
| **GitHub Actions** | CI pipeline (lint, test, Docker build) | Free for public repos, matrix testing across Python 3.11/3.12 |
| **httpx** | Async HTTP client | Used for testing and async API calls |
| **Ruff** | Python linter (in CI) | Fast, replaces flake8/isort/black for linting |

---

## No External Services Required

Everything is **fully self-contained** — no API keys, no cloud accounts, no external
databases to configure:

- SQLite file is created on first run at `data/platform_health.db`
- 7 days of historical data is auto-seeded on startup
- All 24 pipelines are simulated in-memory with realistic metrics
- The simulator and self-healing engine run as background threads inside the FastAPI process
- Dashboard connects to the local API at `http://127.0.0.1:8000`

---

## Swapping for Production Databases

The architecture is database-agnostic via SQLAlchemy. To swap SQLite for a production
database, change one line in `backend/app/config.py`:

### PostgreSQL
```python
DATABASE_URL = "postgresql+asyncpg://user:pass@localhost:5432/health_monitor"
SYNC_DATABASE_URL = "postgresql://user:pass@localhost:5432/health_monitor"
```

### MySQL
```python
DATABASE_URL = "mysql+aiomysql://user:pass@localhost:3306/health_monitor"
SYNC_DATABASE_URL = "mysql+pymysql://user:pass@localhost:3306/health_monitor"
```

No other code changes are needed — SQLAlchemy handles the rest.

---

## Port Reference

| Service | URL | Purpose |
|---------|-----|---------|
| FastAPI API | http://localhost:8000 | REST endpoints |
| Swagger Docs | http://localhost:8000/docs | Interactive API documentation |
| Streamlit Dashboard | http://localhost:8501 | Monitoring UI |
