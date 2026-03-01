# Data Platform Health Monitor — Project Overview

## What Is This?

The Data Platform Health Monitor is a **real-time monitoring dashboard** built for
data platform teams. It simulates the kind of operational tooling that companies like
Airbnb, Uber, and Spotify use internally to keep their data infrastructure healthy.

In any modern data-driven organization, dozens (or hundreds) of data pipelines run
around the clock — syncing CRM records, loading ERP data, refreshing analytics models,
ingesting clickstreams, and more. When something breaks, the blast radius is enormous:
dashboards go stale, ML models train on bad data, and business decisions get made on
incomplete information.

This project addresses that problem with four pillars:

1. **Pipeline Health Monitoring** — See the status of every pipeline at a glance
2. **SLA Compliance Tracking** — Know which pipelines are meeting their freshness targets
3. **Data Quality Scoring** — Measure completeness, accuracy, freshness, and consistency
4. **Self-Healing Automation** — Automatically recover from common failure modes

---

## Who Is This For?

- **Data Engineers** monitoring pipeline health during on-call shifts
- **Analytics Engineers** tracking data freshness before stakeholder syncs
- **Data Platform Leads** reporting SLA compliance to leadership
- **VPs of Data Engineering** wanting a single pane of glass for platform health

---

## The Problem It Solves

| Problem | How This Project Solves It |
|---------|--------------------------|
| "Which pipelines are broken right now?" | Overview page with color-coded health grid |
| "Are we meeting our data freshness SLAs?" | SLA Tracker with compliance % and 7-day trends |
| "How reliable is our data?" | Quality Scorecard with 4-dimension scoring |
| "Can we auto-recover from transient failures?" | Self-Healing engine with exponential backoff |
| "What went wrong and when?" | Real-time alert feed with severity levels |

---

## Architecture at a Glance

The system has three layers:

### 1. Simulation Layer
- **24 realistic data pipelines** modeled after real-world patterns (CRM syncs, ERP loads,
  ML feature refreshes, clickstream ingestion, etc.)
- Each pipeline generates metrics every 5 seconds: status, duration, rows processed,
  freshness, and quality scores
- 7 days of historical data is seeded on startup for trend analysis
- Failure modes are injected randomly (~10% failure rate) with realistic error messages

### 2. Backend Layer (FastAPI)
- **11 REST endpoints** for pipelines, SLA reports, quality metrics, alerts, and healing
- Background threads run the simulator and self-healing engine concurrently
- SQLite database with 6 tables stores all run history, SLA records, quality metrics,
  alerts, and healing events
- Full OpenAPI/Swagger documentation at `/docs`

### 3. Dashboard Layer (Streamlit)
- **5 interactive views** with auto-refresh every 5 seconds
- Built with Plotly for rich, interactive charts (pie charts, bar charts, gauges, radar
  charts, trend lines)
- Drill-down capability: click into any pipeline to see quality trends over time
- Manual retry trigger for failed pipelines directly from the UI

---

## The 24 Simulated Pipelines

These pipelines represent a realistic enterprise data platform:

| Category | Pipelines | Sources |
|----------|-----------|---------|
| **CRM & Sales** | Salesforce Sync | Salesforce |
| **ERP & Supply Chain** | Inventory Load, Shipment Tracker | SAP, WMS |
| **HR & People** | Payroll Extract | Workday |
| **Marketing** | Analytics Refresh, Ad Spend, Email Campaigns, Social Sentiment | Google Analytics, Facebook Ads, Marketo, Twitter |
| **Finance** | GL Reconciliation, Revenue Recognition, Vendor Payments | NetSuite, Stripe, SAP |
| **Product & Engineering** | Clickstream Ingestion, A/B Test Results, User Activity | Kafka, Optimizely, App DB |
| **Data Platform** | Customer 360, Feature Store, dbt Models, Quality Profiler, KPI Snapshot | Multiple internal sources |
| **Operations** | IoT Sensors, Compliance Audit, Partner Data Feed | IoT Hub, Multiple, Partner APIs |

---

## Self-Healing: How It Works

When a pipeline fails, the self-healing engine classifies the failure and applies
the appropriate remediation rule:

```
Pipeline Fails
    │
    ▼
Classify Failure Type (from error message)
    │
    ├── source_timeout ───────► Retry with exponential backoff (2s, 4s, 8s)
    ├── network_error ────────► Retry with short backoff (1s, 2s, 4s)
    ├── auth_expired ─────────► Refresh credentials, retry once
    ├── resource_exhaustion ──► Retry with extended backoff + reduced batch
    ├── dependency_failure ───► Wait for upstream, then retry
    ├── schema_drift ─────────► Quarantine data + alert governance team
    └── data_corruption ──────► Quarantine partition + alert for manual review
```

The engine tracks every healing attempt: which action was taken, which attempt number,
whether it succeeded, and the timing. This data feeds the Self-Healing dashboard view
where teams can monitor their auto-recovery success rate and identify pipelines that
consistently need manual intervention.

---

## Tech Stack

| Component | Technology | Why |
|-----------|-----------|-----|
| API Server | FastAPI | Async-ready, auto-generated docs, type-safe |
| Database | SQLite + SQLAlchemy | Zero-config, portable, good enough for monitoring |
| Dashboard | Streamlit + Plotly | Rapid prototyping, interactive charts, auto-refresh |
| Data Processing | pandas | DataFrame operations for aggregations and transforms |
| Testing | pytest | 18 tests covering API endpoints and business logic |
| CI/CD | GitHub Actions | Matrix testing (Python 3.11/3.12), lint, Docker build |
| Containerization | Docker Compose | Two-service setup (API + Dashboard) |

---

## What Makes This Portfolio-Grade

1. **Realistic domain modeling** — Not a toy example; models real data engineering challenges
2. **Production patterns** — Background workers, health checks, CORS, proper error handling
3. **Self-healing logic** — Goes beyond monitoring into automated remediation
4. **Full test coverage** — 18 tests covering API, simulator, and healing logic
5. **CI/CD pipeline** — GitHub Actions with multi-version matrix testing
6. **Docker-ready** — `docker-compose up` and you're running
7. **Professional documentation** — Architecture diagrams, API reference, project structure
