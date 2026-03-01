# Data Platform Health Monitor

Real-time monitoring dashboard for data pipeline health, SLA compliance, data quality, and self-healing infrastructure. Built for data platform teams to maintain visibility across their entire pipeline ecosystem.

![Python](https://img.shields.io/badge/Python-3.11+-3776ab?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.41-ff4b4b?logo=streamlit&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Streamlit Dashboard                         │
│  ┌──────────┐ ┌───────────┐ ┌──────────┐ ┌──────────┐ ┌────────┐  │
│  │ Overview  │ │SLA Tracker│ │ Quality  │ │  Self-   │ │ Alerts │  │
│  │  Grid     │ │  Charts   │ │Scorecard │ │ Healing  │ │  Feed  │  │
│  └──────────┘ └───────────┘ └──────────┘ └──────────┘ └────────┘  │
└────────────────────────────┬────────────────────────────────────────┘
                             │ HTTP / REST
┌────────────────────────────▼────────────────────────────────────────┐
│                        FastAPI Backend                              │
│  ┌────────────┐  ┌──────────────┐  ┌─────────────┐  ┌───────────┐ │
│  │ /pipelines │  │ /sla/report  │  │  /quality   │  │  /alerts  │ │
│  │ /history   │  │              │  │  /history   │  │  /healing │ │
│  │ /retry     │  │              │  │             │  │  /summary │ │
│  └────────────┘  └──────────────┘  └─────────────┘  └───────────┘ │
└──────┬──────────────────┬──────────────────┬────────────────────────┘
       │                  │                  │
┌──────▼──────┐  ┌────────▼────────┐  ┌──────▼──────┐
│  Pipeline   │  │  Self-Healing   │  │   SQLite    │
│  Simulator  │  │    Engine       │  │  Database   │
│  (24 pipes) │  │  (auto-retry)   │  │  (persist)  │
└─────────────┘  └─────────────────┘  └─────────────┘
```

### Key Components

| Component | Description |
|-----------|-------------|
| **Pipeline Simulator** | 24 realistic data pipelines generating metrics every 5 seconds |
| **Self-Healing Engine** | Exponential backoff retries, quarantine rules, auto-remediation |
| **FastAPI Backend** | REST API with pipeline status, SLA reports, quality metrics, alerts |
| **Streamlit Dashboard** | 5 interactive views with Plotly charts, auto-refresh, drill-downs |
| **SQLite Database** | Stores run history, SLA records, quality metrics, alerts, healing events |

---

## Dashboard Views

### 1. Overview
Pipeline health grid with color-coded status cards, KPI metrics, status distribution pie chart, and top pipelines by throughput.

### 2. SLA Tracker
Compliance percentage by pipeline with configurable time windows (1–30 days), 95% target line, and detailed met/missed breakdown.

### 3. Data Quality Scorecard
Four quality dimensions (completeness, accuracy, freshness, consistency) with radar chart, per-pipeline scores, and historical trend drill-down.

### 4. Self-Healing Status
Auto-recovery success rate gauge, remediation rules reference, recent healing events log, and manual retry trigger.

### 5. Alerts
Real-time alert feed with severity filtering, alert timeline chart, and critical/warning/info categorization.

---

## Simulated Pipelines (24)

| Pipeline | Source | Schedule |
|----------|--------|----------|
| CRM Salesforce Sync | Salesforce | Every 15 min |
| ERP Inventory Load | SAP | Hourly |
| HR Payroll Extract | Workday | Daily |
| Marketing Analytics Refresh | Google Analytics | Every 30 min |
| Clickstream Event Ingestion | Kafka | Real-time |
| Customer 360 Build | Multiple | Daily |
| ML Feature Store Refresh | Snowflake | Hourly |
| IoT Sensor Aggregation | IoT Hub | Real-time |
| dbt Dimension Model Build | Snowflake Raw | Daily |
| ... and 15 more | | |

---

## Self-Healing Rules

| Failure Type | Action | Max Retries | Success Rate |
|-------------|--------|-------------|-------------|
| Source Timeout | Retry with backoff | 3 | ~75% |
| Schema Drift | Quarantine + alert | 0 | Manual |
| Resource Exhaustion | Retry with backoff | 2 | ~60% |
| Network Error | Retry with backoff | 3 | ~85% |
| Auth Expired | Refresh + retry | 1 | ~90% |
| Data Corruption | Quarantine + alert | 0 | Manual |
| Dependency Failure | Wait + retry | 3 | ~70% |

---

## Quick Start

### Prerequisites
- Python 3.11+
- pip

### Install & Run

```bash
# Clone the repository
git clone https://github.com/yourusername/data-platform-health-monitor.git
cd data-platform-health-monitor

# Install dependencies
pip install -r requirements.txt

# Start the API server (terminal 1)
uvicorn backend.app.main:app --reload

# Start the dashboard (terminal 2)
streamlit run frontend/dashboard.py
```

The API runs at **http://localhost:8000** and the dashboard at **http://localhost:8501**.

### Docker

```bash
docker-compose up --build
```

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/pipelines` | List all pipelines with current status |
| GET | `/pipelines/{id}` | Get single pipeline details |
| GET | `/pipelines/{id}/history` | Run history for a pipeline |
| GET | `/sla/report?days=7` | SLA compliance summary |
| GET | `/quality` | Latest quality metrics per pipeline |
| GET | `/quality/{id}/history` | Quality trend for a pipeline |
| GET | `/alerts?severity=critical` | Alert feed with optional filter |
| POST | `/alerts/{id}/acknowledge` | Acknowledge an alert |
| GET | `/healing/summary` | Self-healing stats and recent events |
| POST | `/pipelines/{id}/retry` | Manually retry a failed pipeline |
| GET | `/health` | API health check |

---

## Running Tests

```bash
pytest tests/ -v
```

---

## Project Structure

```
data-platform-health-monitor/
├── backend/
│   └── app/
│       ├── main.py          # FastAPI application & routes
│       ├── models.py         # SQLAlchemy models (6 tables)
│       ├── config.py         # Configuration & env vars
│       ├── pipelines.py      # 24 pipeline definitions
│       ├── simulator.py      # Mock data pipeline simulator
│       └── healing.py        # Self-healing logic & rules
├── frontend/
│   └── dashboard.py          # Streamlit dashboard (5 views)
├── tests/
│   ├── test_api.py           # API endpoint tests
│   └── test_simulator.py     # Simulator & healing tests
├── .github/workflows/
│   └── ci.yml                # GitHub Actions CI
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── README.md
```

---

## Tech Stack

- **Backend**: Python 3.11+, FastAPI, SQLAlchemy, SQLite
- **Frontend**: Streamlit, Plotly
- **Data**: pandas, simulated pipeline metrics
- **Infrastructure**: Docker, GitHub Actions CI
- **Testing**: pytest

---

## License

MIT
