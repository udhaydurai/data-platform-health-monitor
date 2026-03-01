# Demo Script — Data Platform Health Monitor

> Estimated demo time: **8–10 minutes**
>
> This script walks through a live demonstration of all five dashboard views,
> the API layer, and the self-healing engine. Use it for portfolio presentations,
> interviews, or team showcases.

---

## Pre-Demo Setup (2 minutes before)

```bash
# Terminal 1 — Start the API server
cd data-platform-health-monitor
pip install -r requirements.txt
python -m uvicorn backend.app.main:app --reload

# Terminal 2 — Start the dashboard
python -m streamlit run frontend/dashboard.py
```

Verify both are running:
- API: http://localhost:8000/health → should return `{"status": "healthy"}`
- Dashboard: http://localhost:8501 → should show the Overview page

> **Tip:** Start both services ~30 seconds before the demo so historical data has
> time to seed and a few simulation ticks have run. The dashboard will have live
> data flowing immediately.

---

## Part 1: The Big Picture (1 minute)

### Talking Points

> "This is a real-time monitoring dashboard for a data platform with 24 pipelines.
> Think of it as what a data engineering team at a Series C+ company uses to monitor
> their entire pipeline ecosystem — CRM syncs, ERP loads, ML feature refreshes,
> clickstream ingestion, and more."

> "It updates every 5 seconds with fresh metrics. Everything you see is simulated
> but modeled after real-world patterns — realistic failure rates, SLA targets,
> and quality dimensions."

---

## Part 2: Overview Page (2 minutes)

### What to Show

1. **KPI metrics row** at the top — Total Pipelines, Healthy count, Failed count,
   Warnings, SLA Compliance %, and Average Quality Score
2. **Health grid** — Point out the color coding:
   - Green = success
   - Red = failed
   - Yellow = warning
   - Blue = running
   - Gray = idle
3. **Status distribution pie chart** — Shows the proportion of healthy vs unhealthy
4. **Top 10 pipelines by rows processed** — Demonstrates throughput visibility
5. **Detailed table** at the bottom — Sortable, shows all metrics per pipeline

### Key Callout

> "Notice how the grid refreshes automatically. That red card you see? That's a
> pipeline that just failed. In about 10 seconds, our self-healing engine will
> try to auto-recover it. Let's keep an eye on it."

---

## Part 3: SLA Tracker (1.5 minutes)

### What to Show

1. **Switch to "SLA Tracker"** in the sidebar
2. **Overall compliance metric** — Show the platform-wide SLA compliance %
3. **Time window selector** — Change from 7 days to 1 day to show the difference
4. **Horizontal bar chart** — Point out:
   - The **yellow dashed line at 95%** — that's the target
   - Green bars (meeting SLA) vs red bars (missing SLA)
   - Which pipelines are the worst offenders
5. **Detailed table** — Met vs Missed counts per pipeline

### Key Callout

> "SLA compliance is the #1 metric a VP of Data Engineering cares about. This view
> answers 'are we delivering data on time?' at a glance. You can see that our
> real-time pipelines like IoT Sensor Aggregation have tighter SLAs — 3 minutes —
> while daily batch jobs like Customer 360 Build have 180 minutes."

---

## Part 4: Data Quality Scorecard (2 minutes)

### What to Show

1. **Switch to "Data Quality"** in the sidebar
2. **Five KPI metrics** — Completeness, Accuracy, Freshness, Consistency, Overall
3. **Radar chart** — Shows the four quality dimensions as a shape
   - A perfect pipeline would be a full square touching 100% on all axes
   - Point out which dimension is weakest across the platform
4. **Per-pipeline quality bar chart** — Color-coded from red (low) to green (high)
5. **Drill-down** — Select a specific pipeline from the dropdown:
   - Shows a time-series line chart of all four quality dimensions over 7 days
   - Demonstrate how you can investigate quality degradation trends

### Key Callout

> "Data quality isn't just 'does the pipeline run?' — it's 'is the data any good?'
> We measure four dimensions: completeness (are all rows present?), accuracy (are
> values correct?), freshness (is data up to date?), and consistency (do related
> tables agree?). This is what modern data governance looks like."

---

## Part 5: Self-Healing Engine (2 minutes)

### What to Show

1. **Switch to "Self-Healing"** in the sidebar
2. **Success rate gauge** — Shows auto-recovery success rate with a target of 80%
3. **Outcomes bar chart** — Successes vs Failures side by side
4. **Remediation rules table** — Walk through the seven rules:
   - "Source timeout? Retry 3 times with exponential backoff."
   - "Schema drift? You can't auto-fix that — quarantine and alert."
   - "Auth expired? Refresh the token and retry once."
5. **Recent healing events log** — Show the green checkmarks (healed) and red X's (failed)
6. **Manual retry** — If there's a failed pipeline, demonstrate the retry button:
   - Select the pipeline
   - Click "Trigger Manual Retry"
   - Watch the result

### Key Callout

> "This is what separates a mature data platform from a basic one. Instead of
> paging an engineer at 2 AM for a transient network error, the system retries
> with exponential backoff. It only escalates to a human when the failure is
> something that genuinely needs manual attention — like a schema change or
> data corruption."

---

## Part 6: Alerts Feed (1 minute)

### What to Show

1. **Switch to "Alerts"** in the sidebar
2. **Summary counts** — Total, Critical, Warning, Info
3. **Alert timeline chart** — Shows when alerts fired, stacked by severity
4. **Severity filter** — Switch to "critical" to show only critical alerts
5. **Alert feed** — Point out the different types:
   - Red: Pipeline failures with error details
   - Yellow: Slow executions (completed but missed SLA)
   - Blue: Self-healing success notifications

### Key Callout

> "Every alert is actionable. Critical means something is broken and may need
> intervention. Warning means it's slow but still running. Info tells you the
> system auto-recovered — no action needed. This is what an on-call engineer
> sees during their shift."

---

## Part 7: API Layer (1 minute)

### What to Show

1. Open **http://localhost:8000/docs** in the browser
2. Show the **Swagger UI** with all 11 endpoints
3. Expand one endpoint (e.g., `GET /pipelines`) and click "Try it out" → "Execute"
4. Show the JSON response with live data
5. Mention key endpoints:
   - `GET /sla/report?days=7` — SLA compliance summary
   - `POST /pipelines/{id}/retry` — Programmatic retry trigger
   - `GET /healing/summary` — Self-healing stats

### Key Callout

> "The API is fully documented with OpenAPI/Swagger. Every endpoint the dashboard
> uses is available programmatically. You could plug this into PagerDuty, Slack
> alerts, or a custom CLI tool."

---

## Closing (30 seconds)

### Talking Points

> "To summarize — this is a full-stack data platform monitoring system with:
> - 24 realistic pipelines generating live metrics
> - 5 dashboard views covering health, SLAs, quality, self-healing, and alerts
> - An auto-remediation engine that handles 7 different failure types
> - A REST API with 11 endpoints
> - Full test coverage, CI/CD, and Docker support
>
> It's the kind of internal tooling that data platform teams at top-tier companies
> build and maintain. Everything here is production-pattern code — not a toy demo."

---

## Common Questions & Answers

**Q: Why Streamlit instead of React?**
> Streamlit allows rapid iteration for data-heavy dashboards. In a real production
> setting, you'd likely migrate to React + D3 for more control, but Streamlit is
> ideal for internal tooling and prototyping.

**Q: Why SQLite instead of Postgres?**
> Zero-config portability. The architecture is database-agnostic via SQLAlchemy —
> swapping to Postgres is a one-line config change.

**Q: How would this scale to hundreds of pipelines?**
> The API layer is stateless and horizontally scalable. You'd swap SQLite for
> Postgres, add Redis for caching, and deploy behind a load balancer. The
> Streamlit dashboard would be replaced with a React app using WebSocket
> subscriptions for real-time updates.

**Q: Is the self-healing logic realistic?**
> Yes. Exponential backoff with jitter is the industry standard (used by AWS, GCP).
> Quarantining on schema drift is best practice from data mesh architectures.
> The success rates are calibrated to real-world observations.

**Q: How would you add real pipelines instead of simulated ones?**
> Replace the simulator with adapters for your orchestrator (Airflow, Dagster,
> Prefect). The Pipeline model and API layer stay the same — you just change
> the data source from simulation to real telemetry.
