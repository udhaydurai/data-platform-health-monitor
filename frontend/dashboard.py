"""Streamlit dashboard — the main entry point for the UI."""

import streamlit as st

st.set_page_config(
    page_title="Data Platform Health Monitor",
    page_icon="🔬",
    layout="wide",
    initial_sidebar_state="expanded",
)

import requests
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime

API_BASE = "http://127.0.0.1:8000"

# ── Custom CSS ──────────────────────────────────────────────────────────────

st.markdown("""
<style>
    .main .block-container { padding-top: 1rem; max-width: 1400px; }
    div[data-testid="stMetric"] {
        background: linear-gradient(135deg, #1e1e2e 0%, #2d2d44 100%);
        border: 1px solid #3d3d5c;
        border-radius: 12px;
        padding: 16px 20px;
        box-shadow: 0 4px 6px rgba(0,0,0,0.3);
    }
    div[data-testid="stMetric"] label { color: #a0a0c0 !important; font-size: 0.85rem !important; }
    div[data-testid="stMetric"] [data-testid="stMetricValue"] { color: #e0e0ff !important; }
    .status-card {
        border-radius: 10px;
        padding: 14px;
        margin: 4px;
        text-align: center;
        font-weight: 600;
        font-size: 0.78rem;
        box-shadow: 0 2px 4px rgba(0,0,0,0.2);
        color: #fff;
    }
    .status-success { background: linear-gradient(135deg, #1a6b3c, #22884d); }
    .status-failed  { background: linear-gradient(135deg, #8b1a1a, #b22222); }
    .status-warning { background: linear-gradient(135deg, #8b6914, #b8860b); }
    .status-running { background: linear-gradient(135deg, #1a4a8b, #1e6fbf); }
    .status-idle    { background: linear-gradient(135deg, #3d3d5c, #52527a); }
    .alert-critical { border-left: 4px solid #ff4444; padding: 8px 12px; margin: 4px 0; background: #2a1a1a; border-radius: 0 8px 8px 0; }
    .alert-warning  { border-left: 4px solid #ffaa00; padding: 8px 12px; margin: 4px 0; background: #2a2a1a; border-radius: 0 8px 8px 0; }
    .alert-info     { border-left: 4px solid #4488ff; padding: 8px 12px; margin: 4px 0; background: #1a1a2a; border-radius: 0 8px 8px 0; }
    .heal-success { color: #44cc88; font-weight: 700; }
    .heal-fail    { color: #ff6666; font-weight: 700; }
</style>
""", unsafe_allow_html=True)


# ── Helpers ─────────────────────────────────────────────────────────────────

@st.cache_data(ttl=4)
def fetch(endpoint: str, params: dict | None = None):
    try:
        r = requests.get(f"{API_BASE}{endpoint}", params=params, timeout=5)
        r.raise_for_status()
        return r.json()
    except Exception:
        return None


def status_color(s: str) -> str:
    return {"success": "#22c55e", "failed": "#ef4444", "warning": "#eab308", "running": "#3b82f6"}.get(s, "#6b7280")


def severity_icon(s: str) -> str:
    return {"critical": "🔴", "warning": "🟡", "info": "🔵"}.get(s, "⚪")


# ── Sidebar ─────────────────────────────────────────────────────────────────

with st.sidebar:
    st.title("Data Platform Health Monitor")
    st.caption("Real-time pipeline monitoring")
    st.divider()
    page = st.radio("Navigation", [
        "Overview",
        "SLA Tracker",
        "Data Quality",
        "Self-Healing",
        "Alerts",
    ], label_visibility="collapsed")
    st.divider()
    auto_refresh = st.toggle("Auto-refresh (5s)", value=True)
    if auto_refresh:
        st.query_params["r"] = str(datetime.utcnow().timestamp())
        import time
        time.sleep(0.01)

    st.divider()
    st.markdown("**API Status**")
    health = fetch("/health")
    if health:
        st.success("Backend Online")
    else:
        st.error("Backend Offline — start the API server")


# ── PAGE: Overview ──────────────────────────────────────────────────────────

if page == "Overview":
    pipelines = fetch("/pipelines")
    if not pipelines:
        st.warning("Cannot connect to API. Run: `uvicorn backend.app.main:app`")
        st.stop()

    df = pd.DataFrame(pipelines)

    # KPI row
    total = len(df)
    ok = len(df[df["status"] == "success"])
    failed = len(df[df["status"] == "failed"])
    warning = len(df[df["status"] == "warning"])
    running = len(df[df["status"] == "running"])
    avg_quality = round(df["quality_score"].mean(), 1)

    sla = fetch("/sla/report", {"days": 1})
    sla_pct = sla["overall_compliance_pct"] if sla else 0

    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("Total Pipelines", total)
    k2.metric("Healthy", ok, delta=f"{round(ok/total*100)}%")
    k3.metric("Failed", failed, delta=f"-{failed}" if failed else "0", delta_color="inverse")
    k4.metric("Warnings", warning)
    k5.metric("SLA Compliance", f"{sla_pct}%")
    k6.metric("Avg Quality", f"{avg_quality}%")

    st.divider()

    # Pipeline health grid
    st.subheader("Pipeline Health Grid")
    cols_per_row = 6
    for i in range(0, len(df), cols_per_row):
        cols = st.columns(cols_per_row)
        for j, col in enumerate(cols):
            idx = i + j
            if idx >= len(df):
                break
            row = df.iloc[idx]
            css_class = f"status-{row['status']}"
            freshness = f"{row['freshness_hours']:.1f}h"
            col.markdown(
                f'<div class="status-card {css_class}">'
                f'<div style="font-size:0.7rem;opacity:0.8">{row["source_system"]}</div>'
                f'{row["name"]}'
                f'<div style="font-size:0.65rem;margin-top:4px;opacity:0.8">'
                f'Q: {row["quality_score"]}% · F: {freshness}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    st.divider()

    # Status distribution & rows processed
    c1, c2 = st.columns(2)
    with c1:
        status_counts = df["status"].value_counts().reset_index()
        status_counts.columns = ["status", "count"]
        color_map = {"success": "#22c55e", "failed": "#ef4444", "warning": "#eab308", "running": "#3b82f6", "idle": "#6b7280"}
        fig = px.pie(status_counts, values="count", names="status",
                     color="status", color_discrete_map=color_map,
                     title="Pipeline Status Distribution", hole=0.45)
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font_color="#ccc", margin=dict(t=40, b=20, l=20, r=20),
        )
        st.plotly_chart(fig, use_container_width=True)

    with c2:
        top = df.nlargest(10, "rows_processed")
        fig = px.bar(top, x="rows_processed", y="name", orientation="h",
                     title="Top 10 Pipelines by Rows Processed",
                     color="status", color_discrete_map=color_map)
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font_color="#ccc", yaxis_title="", xaxis_title="Rows",
            margin=dict(t=40, b=20, l=20, r=20),
        )
        st.plotly_chart(fig, use_container_width=True)

    # Detailed table
    st.subheader("All Pipelines")
    display_df = df[["name", "source_system", "target_system", "status", "schedule",
                      "duration_seconds", "rows_processed", "quality_score", "freshness_hours"]].copy()
    display_df["duration_seconds"] = display_df["duration_seconds"].round(1)
    display_df.columns = ["Pipeline", "Source", "Target", "Status", "Schedule",
                          "Duration (s)", "Rows", "Quality %", "Freshness (h)"]
    st.dataframe(display_df, use_container_width=True, hide_index=True)


# ── PAGE: SLA Tracker ──────────────────────────────────────────────────────

elif page == "SLA Tracker":
    st.header("SLA Compliance Tracker")

    days = st.selectbox("Time window", [1, 3, 7, 14, 30], index=2)
    sla = fetch("/sla/report", {"days": days})
    if not sla:
        st.warning("Cannot load SLA data")
        st.stop()

    # Top-level metrics
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Overall Compliance", f"{sla['overall_compliance_pct']}%")
    k2.metric("Total Runs", f"{sla['total_runs']:,}")
    k3.metric("SLAs Met", f"{sla['total_met']:,}")
    k4.metric("SLAs Missed", f"{sla['total_missed']:,}", delta_color="inverse")

    st.divider()

    pdf = pd.DataFrame(sla["pipelines"])
    if pdf.empty:
        st.info("No SLA data yet")
        st.stop()

    # Compliance bar chart
    pdf_sorted = pdf.sort_values("compliance_pct")
    colors = ["#ef4444" if v < 90 else "#eab308" if v < 95 else "#22c55e" for v in pdf_sorted["compliance_pct"]]
    fig = go.Figure(go.Bar(
        x=pdf_sorted["compliance_pct"],
        y=pdf_sorted["pipeline_name"],
        orientation="h",
        marker_color=colors,
        text=pdf_sorted["compliance_pct"].apply(lambda v: f"{v}%"),
        textposition="auto",
    ))
    fig.add_vline(x=95, line_dash="dash", line_color="#eab308", annotation_text="95% Target")
    fig.update_layout(
        title=f"SLA Compliance by Pipeline ({days}-day window)",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font_color="#ccc", xaxis_title="Compliance %", yaxis_title="",
        margin=dict(t=40, b=20, l=20, r=20), height=max(400, len(pdf) * 28),
    )
    st.plotly_chart(fig, use_container_width=True)

    # Met vs Missed table
    st.subheader("Detailed SLA Report")
    display = pdf[["pipeline_name", "total_runs", "met_count", "missed_count", "compliance_pct", "sla_target_minutes"]].copy()
    display.columns = ["Pipeline", "Total Runs", "Met", "Missed", "Compliance %", "SLA Target (min)"]
    st.dataframe(display, use_container_width=True, hide_index=True)


# ── PAGE: Data Quality ─────────────────────────────────────────────────────

elif page == "Data Quality":
    st.header("Data Quality Scorecard")

    quality = fetch("/quality", {"days": 7})
    if not quality:
        st.warning("Cannot load quality data")
        st.stop()

    qdf = pd.DataFrame(quality)
    if qdf.empty:
        st.info("No quality data yet")
        st.stop()

    avg_comp = round(qdf["completeness"].mean(), 1)
    avg_acc = round(qdf["accuracy"].mean(), 1)
    avg_fresh = round(qdf["freshness"].mean(), 1)
    avg_cons = round(qdf["consistency"].mean(), 1)
    avg_overall = round(qdf["overall_score"].mean(), 1)

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Completeness", f"{avg_comp}%")
    k2.metric("Accuracy", f"{avg_acc}%")
    k3.metric("Freshness", f"{avg_fresh}%")
    k4.metric("Consistency", f"{avg_cons}%")
    k5.metric("Overall", f"{avg_overall}%")

    st.divider()

    # Radar chart of dimensions
    c1, c2 = st.columns(2)
    with c1:
        categories = ["Completeness", "Accuracy", "Freshness", "Consistency"]
        values = [avg_comp, avg_acc, avg_fresh, avg_cons]
        fig = go.Figure(go.Scatterpolar(
            r=values + [values[0]],
            theta=categories + [categories[0]],
            fill="toself",
            fillcolor="rgba(59,130,246,0.2)",
            line_color="#3b82f6",
        ))
        fig.update_layout(
            title="Quality Dimensions (Platform Average)",
            polar=dict(
                radialaxis=dict(visible=True, range=[80, 100], tickfont=dict(color="#888")),
                bgcolor="rgba(0,0,0,0)",
            ),
            paper_bgcolor="rgba(0,0,0,0)",
            font_color="#ccc",
            margin=dict(t=60, b=20, l=60, r=60),
        )
        st.plotly_chart(fig, use_container_width=True)

    with c2:
        fig = px.bar(
            qdf.sort_values("overall_score"),
            x="overall_score", y="pipeline_name", orientation="h",
            title="Quality Score by Pipeline",
            color="overall_score",
            color_continuous_scale=["#ef4444", "#eab308", "#22c55e"],
            range_color=[80, 100],
        )
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font_color="#ccc", xaxis_title="Quality Score", yaxis_title="",
            margin=dict(t=40, b=20, l=20, r=20), height=max(400, len(qdf) * 26),
        )
        st.plotly_chart(fig, use_container_width=True)

    # Drill-down
    st.subheader("Pipeline Quality Drill-down")
    selected = st.selectbox("Select pipeline", qdf["pipeline_name"].tolist())
    if selected:
        pid = qdf[qdf["pipeline_name"] == selected]["pipeline_id"].iloc[0]
        hist = fetch(f"/quality/{pid}/history", {"days": 7})
        if hist:
            hdf = pd.DataFrame(hist)
            if not hdf.empty:
                hdf["recorded_at"] = pd.to_datetime(hdf["recorded_at"])
                melted = hdf.melt(
                    id_vars=["recorded_at"],
                    value_vars=["completeness", "accuracy", "freshness", "consistency"],
                    var_name="Dimension", value_name="Score",
                )
                fig = px.line(melted, x="recorded_at", y="Score", color="Dimension",
                              title=f"Quality Trend — {selected}",
                              color_discrete_map={
                                  "completeness": "#3b82f6", "accuracy": "#22c55e",
                                  "freshness": "#eab308", "consistency": "#a855f7",
                              })
                fig.update_layout(
                    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                    font_color="#ccc", margin=dict(t=40, b=20, l=20, r=20),
                )
                st.plotly_chart(fig, use_container_width=True)

    # Full quality table
    st.subheader("All Quality Metrics")
    display = qdf[["pipeline_name", "completeness", "accuracy", "freshness", "consistency", "overall_score"]].copy()
    display.columns = ["Pipeline", "Completeness", "Accuracy", "Freshness", "Consistency", "Overall"]
    st.dataframe(display, use_container_width=True, hide_index=True)


# ── PAGE: Self-Healing ─────────────────────────────────────────────────────

elif page == "Self-Healing":
    st.header("Self-Healing Pipeline Status")

    healing = fetch("/healing/summary")
    if not healing:
        st.warning("Cannot load healing data")
        st.stop()

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Healing Events", healing["total_events"])
    k2.metric("Success Rate", f"{healing['success_rate']}%")
    k3.metric("Auto-Heal Enabled", f"{healing['pipelines_auto_heal_enabled']} pipelines")
    k4.metric("Needs Manual Fix", healing["pipelines_needing_manual"], delta_color="inverse")

    st.divider()

    # Success vs failure gauge
    c1, c2 = st.columns(2)
    with c1:
        fig = go.Figure(go.Indicator(
            mode="gauge+number+delta",
            value=healing["success_rate"],
            title={"text": "Auto-Recovery Success Rate", "font": {"color": "#ccc"}},
            delta={"reference": 80, "increasing": {"color": "#22c55e"}, "decreasing": {"color": "#ef4444"}},
            gauge={
                "axis": {"range": [0, 100], "tickcolor": "#888"},
                "bar": {"color": "#3b82f6"},
                "bgcolor": "#1e1e2e",
                "steps": [
                    {"range": [0, 60], "color": "#3b1a1a"},
                    {"range": [60, 80], "color": "#3b2a1a"},
                    {"range": [80, 100], "color": "#1a3b1a"},
                ],
                "threshold": {"line": {"color": "#eab308", "width": 3}, "thickness": 0.8, "value": 80},
            },
            number={"suffix": "%", "font": {"color": "#e0e0ff"}},
        ))
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)", font_color="#ccc",
            margin=dict(t=60, b=20, l=40, r=40), height=300,
        )
        st.plotly_chart(fig, use_container_width=True)

    with c2:
        fig = go.Figure(data=[
            go.Bar(name="Successes", x=["Healing Outcomes"], y=[healing["total_successes"]], marker_color="#22c55e"),
            go.Bar(name="Failures", x=["Healing Outcomes"], y=[healing["total_failures"]], marker_color="#ef4444"),
        ])
        fig.update_layout(
            barmode="group", title="Healing Outcomes",
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font_color="#ccc", margin=dict(t=40, b=20, l=20, r=20), height=300,
        )
        st.plotly_chart(fig, use_container_width=True)

    # Remediation rules reference
    st.subheader("Auto-Remediation Rules")
    from backend.app.healing import REMEDIATION_RULES
    rules_data = []
    for ftype, rule in REMEDIATION_RULES.items():
        rules_data.append({
            "Failure Type": ftype.replace("_", " ").title(),
            "Action": rule["action"].replace("_", " ").title(),
            "Max Retries": rule["max_retries"],
            "Base Delay (s)": rule["base_delay"],
            "Expected Success Rate": f"{rule['success_rate']*100:.0f}%",
            "Description": rule["description"],
        })
    st.dataframe(pd.DataFrame(rules_data), use_container_width=True, hide_index=True)

    # Recent events
    st.subheader("Recent Healing Events")
    events = healing.get("recent_events", [])
    if events:
        for ev in events:
            icon = '<span class="heal-success">✓ HEALED</span>' if ev["success"] else '<span class="heal-fail">✗ FAILED</span>'
            st.markdown(
                f'{icon} &nbsp; **{ev["pipeline_id"]}** — {ev["failure_type"].replace("_", " ")} '
                f'→ {ev["action_taken"].replace("_", " ")} (attempt {ev["attempt_number"]}) '
                f'<span style="color:#888;font-size:0.8rem">{ev["started_at"]}</span>',
                unsafe_allow_html=True,
            )
    else:
        st.info("No healing events recorded yet")

    # Manual retry
    st.subheader("Manual Retry")
    pipelines = fetch("/pipelines")
    if pipelines:
        failed_pipes = [p for p in pipelines if p["status"] == "failed"]
        if failed_pipes:
            selected = st.selectbox("Select failed pipeline to retry",
                                     [p["name"] for p in failed_pipes])
            if selected:
                pid = next(p["id"] for p in failed_pipes if p["name"] == selected)
                if st.button("Trigger Manual Retry", type="primary"):
                    try:
                        r = requests.post(f"{API_BASE}/pipelines/{pid}/retry", timeout=10)
                        result = r.json()
                        if result.get("success"):
                            st.success(result["message"])
                        else:
                            st.error(result["message"])
                    except Exception as e:
                        st.error(f"Retry request failed: {e}")
        else:
            st.success("No pipelines currently in failed state")


# ── PAGE: Alerts ────────────────────────────────────────────────────────────

elif page == "Alerts":
    st.header("Alert Feed")

    severity_filter = st.selectbox("Filter by severity", ["all", "critical", "warning", "info"])
    params = {"limit": 100}
    if severity_filter != "all":
        params["severity"] = severity_filter

    alerts = fetch("/alerts", params)
    if not alerts:
        st.info("No alerts to display")
        st.stop()

    # Summary counts
    adf = pd.DataFrame(alerts)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Alerts", len(adf))
    c2.metric("Critical", len(adf[adf["severity"] == "critical"]))
    c3.metric("Warning", len(adf[adf["severity"] == "warning"]))
    c4.metric("Info", len(adf[adf["severity"] == "info"]))

    st.divider()

    # Alert timeline
    adf["created_at"] = pd.to_datetime(adf["created_at"])
    adf["hour"] = adf["created_at"].dt.floor("h")
    timeline = adf.groupby(["hour", "severity"]).size().reset_index(name="count")
    if not timeline.empty:
        fig = px.bar(timeline, x="hour", y="count", color="severity",
                     color_discrete_map={"critical": "#ef4444", "warning": "#eab308", "info": "#3b82f6"},
                     title="Alert Timeline")
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font_color="#ccc", margin=dict(t=40, b=20, l=20, r=20),
        )
        st.plotly_chart(fig, use_container_width=True)

    # Alert feed
    st.subheader("Recent Alerts")
    for alert in alerts[:50]:
        css = f"alert-{alert['severity']}"
        icon = severity_icon(alert["severity"])
        ack = " ✔ Acknowledged" if alert["acknowledged"] else ""
        st.markdown(
            f'<div class="{css}">'
            f'{icon} <strong>[{alert["severity"].upper()}]</strong> '
            f'{alert["message"]} '
            f'<span style="color:#888;font-size:0.8rem">{alert["created_at"]}{ack}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )


# ── Auto-refresh ────────────────────────────────────────────────────────────

if auto_refresh:
    import time as _time
    _time.sleep(5)
    st.rerun()
