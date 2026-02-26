#!/usr/bin/env python3
"""LLM Observability — usage, cost, latency, trends, projections."""
import os
from datetime import datetime, timedelta, timezone

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st

API_BASE = os.environ.get("LLM_OBS_API_URL", "http://localhost:8000")

# ─── Theme: polished, modern dashboard ───────────────────────────────────────
st.set_page_config(
    page_title="LLM Observability",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
    :root {
        --bg: #f1f5f9;
        --card: #ffffff;
        --card-shadow: 0 1px 3px 0 rgba(0,0,0,.06), 0 1px 2px -1px rgba(0,0,0,.06);
        --card-shadow-hover: 0 10px 15px -3px rgba(0,0,0,.06), 0 4px 6px -4px rgba(0,0,0,.04);
        --accent: #4f46e5;
        --accent-soft: rgba(79, 70, 229, 0.08);
        --text: #0f172a;
        --text-muted: #475569;
        --border: #e2e8f0;
        --success: #059669;
        --danger: #dc2626;
    }
    * {
        font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
        -webkit-font-smoothing: antialiased;
        -moz-osx-font-smoothing: grayscale;
    }
    .stApp { background: var(--bg); }
    .main .block-container { padding: 2rem 2.5rem; max-width: 1600px; }
    
    .kpi-card {
        background: var(--card);
        border: 1px solid var(--border);
        border-radius: 12px;
        padding: 1.35rem 1.5rem;
        margin-bottom: 0;
        box-shadow: var(--card-shadow);
        transition: box-shadow .2s, border-color .2s;
    }
    .kpi-card:hover { box-shadow: var(--card-shadow-hover); border-color: #cbd5e1; }
    .kpi-card.lead {
        border-left: 4px solid var(--accent);
        background: linear-gradient(to right, var(--accent-soft) 0%, var(--card) 12%);
    }
    .kpi-value { font-size: 1.75rem; font-weight: 700; color: var(--text); letter-spacing: -0.02em; }
    .kpi-card.lead .kpi-value { color: var(--accent); font-size: 1.95rem; }
    .kpi-label { font-size: 0.85rem; color: var(--text-muted); font-weight: 600; margin-bottom: 0.35rem; text-transform: none; }
    .kpi-delta-up { color: var(--success); font-size: 0.85rem; font-weight: 600; }
    .kpi-delta-down { color: var(--danger); font-size: 0.85rem; font-weight: 600; }
    .kpi-delta-neutral { color: var(--text-muted); font-size: 0.85rem; font-weight: 500; }
    
    .section-header {
        font-size: 1.05rem;
        font-weight: 700;
        color: var(--text);
        margin: 2.25rem 0 1rem 0;
        padding-bottom: 0.5rem;
        border-bottom: 2px solid var(--border);
        display: flex;
        align-items: center;
        gap: 0.5rem;
    }
    .section-header::before {
        content: "";
        display: inline-block;
        width: 4px;
        height: 1.1rem;
        background: var(--accent);
        border-radius: 2px;
    }
    
    .hero-wrap { margin-bottom: 1.5rem; }
    .hero-title { font-size: 1.75rem; font-weight: 700; color: var(--text); letter-spacing: -0.03em; margin: 0 0 0.4rem 0; }
    .hero-badge {
        display: inline-block;
        background: var(--card);
        color: #334155;
        font-size: 0.85rem;
        font-weight: 600;
        padding: 0.4rem 0.85rem;
        border-radius: 9999px;
        border: 1px solid var(--border);
        box-shadow: var(--card-shadow);
    }
    
    .metric-card {
        background: var(--card);
        border: 1px solid var(--border);
        border-radius: 12px;
        padding: 1rem 1.25rem;
        box-shadow: var(--card-shadow);
    }
    
    div[data-testid="stPlotlyChart"] {
        background: var(--card);
        border: 1px solid var(--border);
        border-radius: 12px;
        padding: 1rem;
        box-shadow: var(--card-shadow);
    }
    div[data-testid="stDataFrame"] {
        background: var(--card);
        border: 1px solid var(--border);
        border-radius: 12px;
        overflow: hidden;
        box-shadow: var(--card-shadow);
    }
    
    [data-testid="stSidebar"] { background: #f8fafc; border-right: 1px solid var(--border); }
    [data-testid="stSidebar"] label { color: #1e293b !important; font-weight: 600 !important; }
    [data-testid="stSidebar"] .stSelectbox label, [data-testid="stSidebar"] .stSlider label { color: #334155 !important; }
    [data-testid="stSidebar"] [role="radiogroup"] label,
    [data-testid="stSidebar"] [role="radiogroup"] span,
    [data-testid="stSidebar"] [role="radiogroup"] div,
    [data-testid="stSidebar"] [data-testid="stRadio"] label,
    [data-testid="stSidebar"] [data-testid="stRadio"] span { color: #1e293b !important; font-weight: 600 !important; }
    [role="radiogroup"] label, [role="radiogroup"] span { color: #1e293b !important; }
    
    .stTabs [data-baseweb="tab-list"] { background: var(--card); border-radius: 12px 12px 0 0; padding: 0.25rem; border: 1px solid var(--border); border-bottom: none; }
    .stTabs [data-baseweb="tab"] { font-weight: 600; color: #475569; font-size: 0.9rem; }
    .stTabs [aria-selected="true"] { color: var(--accent); background: var(--accent-soft); border-radius: 8px; }
    
    div[data-testid="stDataFrame"] td, div[data-testid="stDataFrame"] th { color: #1e293b !important; }
    
    #MainMenu, footer, header { visibility: hidden; }
</style>
""", unsafe_allow_html=True)


def api_get(path: str, params: dict | None = None) -> dict | list:
    r = requests.get(f"{API_BASE}{path}", params=params, timeout=10)
    r.raise_for_status()
    return r.json()


# Chart palette — indigo-led, cohesive
ACCENT = "#4f46e5"
BLUE, TEAL, AMBER, ROSE = "#4f46e5", "#0d9488", "#d97706", "#e11d48"
PIE_COLORS = ["#4f46e5", "#6366f1", "#0d9488", "#f59e0b", "#8b5cf6"]


def delta_badge(value: float | None, label: str = "vs prev period") -> str:
    if value is None:
        return ""
    if value > 0:
        return f'<span class="kpi-delta-up">↑ {value:+.1f}% {label}</span>'
    if value < 0:
        return f'<span class="kpi-delta-down">↓ {value:.1f}% {label}</span>'
    return f'<span class="kpi-delta-neutral">→ 0% {label}</span>'


# ─── Sidebar ─────────────────────────────────────────────────────────────────
st.sidebar.markdown("### Filters")
try:
    filters_data = api_get("/v1/filters")
except requests.RequestException:
    st.error(f"Cannot reach API at {API_BASE}. Start it with: `python run_api.py`")
    st.stop()

app_ids = filters_data.get("app_ids", [])
user_ids = filters_data.get("user_ids", [])
models = filters_data.get("models", [])

app_filter = st.sidebar.selectbox("App", ["All"] + app_ids) if app_ids else "All"
user_filter = st.sidebar.selectbox("User", ["All"] + user_ids) if user_ids else "All"
model_filter = st.sidebar.selectbox("Model", ["All"] + models) if models else "All"
days = st.sidebar.slider("Last N days", 1, 90, 7)
bucket_hours = st.sidebar.radio("Time bucket", [24, 6, 1], format_func=lambda x: f"{x}h" if x < 24 else "1 day", horizontal=True)

params = {"days": days}
if app_filter != "All":
    params["app_id"] = app_filter
if user_filter != "All":
    params["user_id"] = user_filter
if model_filter != "All":
    params["model"] = model_filter

ts_params = {k: v for k, v in params.items() if k != "days"}
ts_params["bucket_hours"] = bucket_hours

# ─── Fetch data ───────────────────────────────────────────────────────────────
usage_app = api_get("/v1/usage", {"group_by": "app_id", **params})
usage_user = api_get("/v1/usage", {"group_by": "user_id", **params})
usage_model = api_get("/v1/usage", {"group_by": "model", **params})
timeseries = api_get("/v1/timeseries", ts_params)
summary = api_get("/v1/summary", params)
pricing = api_get("/v1/pricing")
try:
    recent_events = api_get("/v1/events", {**params, "limit": 100})
except requests.RequestException:
    recent_events = []

# ─── Empty state ──────────────────────────────────────────────────────────────
if not (usage_app or usage_model or timeseries):
    st.info("No data yet. Start the API, run `python scripts/seed_sample_data.py`, or POST to `/v1/events`.")
    st.stop()

# ─── Header ──────────────────────────────────────────────────────────────────
st.markdown(f"""
<div class="hero-wrap">
    <div class="hero-title">LLM Observability</div>
    <span class="hero-badge">Last {days} days</span>
    <span class="hero-badge" style="margin-left: 0.35rem;">{API_BASE}</span>
</div>
""", unsafe_allow_html=True)

# ─── KPI cards (bento: cost is lead) ──────────────────────────────────────────
comp = summary.get("comparison", {})
req_delta = comp.get("requests_delta_pct")
tok_delta = comp.get("tokens_delta_pct")
cost_delta = comp.get("cost_delta_pct")
cost = summary.get("total_cost_usd", 0) or 0
lat = summary.get("avg_latency_ms")
p95 = summary.get("p95_latency_ms")

col1, col2, col3, col4, col5 = st.columns(5)
with col1:
    st.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">Requests</div>
        <div class="kpi-value">{summary.get("total_requests", 0):,}</div>
        {delta_badge(req_delta)}
    </div>
    """, unsafe_allow_html=True)
with col2:
    st.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">Tokens</div>
        <div class="kpi-value">{summary.get("total_tokens", 0):,}</div>
        {delta_badge(tok_delta)}
    </div>
    """, unsafe_allow_html=True)
with col3:
    st.markdown(f"""
    <div class="kpi-card lead">
        <div class="kpi-label">Cost (USD)</div>
        <div class="kpi-value">${cost:.2f}</div>
        {delta_badge(cost_delta)}
    </div>
    """, unsafe_allow_html=True)
with col4:
    st.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">Avg Latency</div>
        <div class="kpi-value">{f'{lat:.0f} ms' if lat else '—'}</div>
    </div>
    """, unsafe_allow_html=True)
with col5:
    st.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">P95 Latency</div>
        <div class="kpi-value">{f'{p95:.0f} ms' if p95 else '—'}</div>
    </div>
    """, unsafe_allow_html=True)

# ─── Cost projection ─────────────────────────────────────────────────────────
proj = summary.get("projection", {})
st.markdown('<div class="section-header">Cost projection</div>', unsafe_allow_html=True)
pc1, pc2, pc3 = st.columns(3)
with pc1:
    st.markdown(f'<div class="metric-card"><div class="kpi-label">Period cost</div><div class="kpi-value" style="font-size:1.4rem;">${proj.get("period_cost_usd", 0):.2f}</div></div>', unsafe_allow_html=True)
with pc2:
    st.markdown(f'<div class="metric-card"><div class="kpi-label">Daily average</div><div class="kpi-value" style="font-size:1.4rem;">${proj.get("daily_avg_usd", 0):.4f}</div></div>', unsafe_allow_html=True)
with pc3:
    st.markdown(f'<div class="metric-card"><div class="kpi-label">Projected monthly</div><div class="kpi-value" style="font-size:1.4rem; color: var(--accent);">${proj.get("monthly_projected_usd", 0):.2f}</div></div>', unsafe_allow_html=True)

# ─── Usage over time (Plotly) ────────────────────────────────────────────────
# Axis/tick text: dark and readable (fixes faint chart labels)
def _axis_opts():
    return dict(
        zeroline=False,
        gridcolor="#e2e8f0",
        linecolor="#cbd5e1",
        tickfont=dict(family="Plus Jakarta Sans, sans-serif", size=12, color="#1e293b"),
        title=dict(font=dict(family="Plus Jakarta Sans, sans-serif", size=13, color="#0f172a")),
    )
chart_layout = dict(
    paper_bgcolor="#ffffff",
    plot_bgcolor="#ffffff",
    font=dict(family="Plus Jakarta Sans, sans-serif", size=12, color="#0f172a"),
    margin=dict(l=56, r=28, t=28, b=52),
    height=340,
    showlegend=False,
    xaxis=_axis_opts(),
    yaxis=_axis_opts(),
)
st.markdown('<div class="section-header">Usage over time</div>', unsafe_allow_html=True)
if timeseries:
    df_ts = pd.DataFrame(timeseries)
    df_ts["bucket"] = pd.to_datetime(df_ts["bucket"], errors="coerce")
    df_ts = df_ts.dropna(subset=["bucket"])
    if not df_ts.empty:
        tab1, tab2, tab3, tab4 = st.tabs(["Requests", "Tokens", "Cost (USD)", "Latency (ms)"])
        with tab1:
            fig = go.Figure(data=[go.Bar(x=df_ts["bucket"], y=df_ts["requests"], marker_color=BLUE)])
            fig.update_layout(**chart_layout, xaxis_title="", yaxis_title="Requests")
            st.plotly_chart(fig, width="stretch")
        with tab2:
            fig = go.Figure(data=[go.Scatter(x=df_ts["bucket"], y=df_ts["tokens"], fill="tozeroy", line_color=TEAL)])
            fig.update_layout(**chart_layout, xaxis_title="", yaxis_title="Tokens")
            st.plotly_chart(fig, width="stretch")
        with tab3:
            cost_col = df_ts["cost_usd"].fillna(0)
            fig = go.Figure(data=[go.Scatter(x=df_ts["bucket"], y=cost_col, fill="tozeroy", line_color=ACCENT)])
            fig.update_layout(**chart_layout, xaxis_title="", yaxis_title="Cost (USD)")
            st.plotly_chart(fig, width="stretch")
        with tab4:
            lat_col = df_ts["avg_latency_ms"].fillna(0)
            fig = go.Figure(data=[go.Scatter(x=df_ts["bucket"], y=lat_col, line_color=ROSE)])
            fig.update_layout(**chart_layout, xaxis_title="", yaxis_title="Avg Latency (ms)")
            st.plotly_chart(fig, width="stretch")

# ─── Breakdown + distribution charts ─────────────────────────────────────────
pie_layout = dict(
    paper_bgcolor="#ffffff",
    plot_bgcolor="#ffffff",
    font=dict(family="Plus Jakarta Sans, sans-serif", size=11, color="#0f172a"),
    margin=dict(l=20, r=20, t=36, b=20),
    height=240,
    showlegend=True,
    legend=dict(orientation="h", yanchor="bottom", y=-0.22, font=dict(family="Plus Jakarta Sans, sans-serif", size=11, color="#1e293b")),
)
st.markdown('<div class="section-header">Breakdown by app, user & model</div>', unsafe_allow_html=True)
col1, col2, col3 = st.columns(3)
with col1:
    if usage_app:
        df_app = pd.DataFrame(usage_app)
        st.dataframe(df_app.rename(columns={"app_id": "App", "total_requests": "Requests", "total_tokens": "Tokens", "total_cost_usd": "Cost (USD)", "avg_latency_ms": "Latency (ms)"}), width="stretch", hide_index=True)
        if len(df_app) > 0 and "total_cost_usd" in df_app.columns:
            df_pie = df_app.copy()
            df_pie["total_cost_usd"] = df_pie["total_cost_usd"].fillna(0)
            if df_pie["total_cost_usd"].sum() > 0:
                fig = px.pie(df_pie, values="total_cost_usd", names="app_id", color_discrete_sequence=PIE_COLORS)
                fig.update_layout(**pie_layout)
                st.plotly_chart(fig, width="stretch")
    else:
        st.info("No app data.")
with col2:
    if usage_user:
        df_user = pd.DataFrame(usage_user)
        st.dataframe(df_user.rename(columns={"user_id": "User", "total_requests": "Requests", "total_tokens": "Tokens", "total_cost_usd": "Cost (USD)", "avg_latency_ms": "Latency (ms)"}), width="stretch", hide_index=True)
        if len(df_user) > 0 and "total_cost_usd" in df_user.columns:
            df_pie = df_user.copy()
            df_pie["total_cost_usd"] = df_pie["total_cost_usd"].fillna(0)
            if df_pie["total_cost_usd"].sum() > 0:
                fig = px.pie(df_pie, values="total_cost_usd", names="user_id", color_discrete_sequence=PIE_COLORS)
                fig.update_layout(**pie_layout)
                st.plotly_chart(fig, width="stretch")
    else:
        st.info("No user data.")
with col3:
    if usage_model:
        df_model = pd.DataFrame(usage_model)
        st.dataframe(df_model.rename(columns={"model": "Model", "total_requests": "Requests", "total_tokens": "Tokens", "total_cost_usd": "Cost (USD)", "avg_latency_ms": "Latency (ms)"}), width="stretch", hide_index=True)
        if len(df_model) > 0 and "total_cost_usd" in df_model.columns:
            df_bar = df_model.copy()
            df_bar["total_cost_usd"] = df_bar["total_cost_usd"].fillna(0)
            if df_bar["total_cost_usd"].sum() > 0:
                fig = px.bar(df_bar, x="model", y="total_cost_usd", color="total_cost_usd", color_continuous_scale=[[0, "#818cf8"], [0.5, ACCENT], [1, "#6366f1"]])
                fig.update_layout(
                    paper_bgcolor="#ffffff",
                    plot_bgcolor="#ffffff",
                    font=dict(family="Plus Jakarta Sans, sans-serif", size=12, color="#0f172a"),
                    margin=dict(l=20, r=20, t=24, b=60),
                    height=240,
                    xaxis=dict(tickangle=-36, tickfont=dict(size=11, color="#1e293b"), title=dict(font=dict(size=12, color="#0f172a"))),
                    yaxis=dict(tickfont=dict(size=11, color="#1e293b"), title=dict(font=dict(size=12, color="#0f172a"))),
                    showlegend=False,
                )
                st.plotly_chart(fig, width="stretch")
    else:
        st.info("No model data.")

# ─── Token efficiency ────────────────────────────────────────────────────────
if usage_model:
    st.markdown('<div class="section-header">Token efficiency by model</div>', unsafe_allow_html=True)
    df_eff = pd.DataFrame(usage_model)
    df_eff["tokens_per_request"] = (df_eff["total_tokens"] / df_eff["total_requests"].replace(0, 1)).round(0)
    df_eff["cost_per_1k_tokens"] = ((df_eff["total_cost_usd"].fillna(0) / df_eff["total_tokens"].replace(0, 1)) * 1000).round(6)
    st.dataframe(df_eff[["model", "total_requests", "tokens_per_request", "cost_per_1k_tokens", "total_cost_usd"]].rename(
        columns={"model": "Model", "total_requests": "Requests", "tokens_per_request": "Tokens/Request", "cost_per_1k_tokens": "Cost/1K tokens (USD)", "total_cost_usd": "Total Cost (USD)"}
    ), width="stretch", hide_index=True)

# ─── Recent events (drill-down) ───────────────────────────────────────────────
st.markdown('<div class="section-header">Recent events</div>', unsafe_allow_html=True)
if recent_events:
    df_ev = pd.DataFrame(recent_events)
    df_ev["created_at"] = pd.to_datetime(df_ev["created_at"], errors="coerce")
    st.dataframe(df_ev, width="stretch", hide_index=True, column_config={"created_at": st.column_config.DatetimeColumn(format="YYYY-MM-DD HH:mm")})
else:
    st.info("No recent events.")

# ─── Model pricing reference ───────────────────────────────────────────────────
with st.expander("Model pricing reference (built-in)"):
    df_price = pd.DataFrame(pricing.get("models", []))
    if not df_price.empty:
        st.dataframe(df_price, width="stretch", hide_index=True)
    st.caption("Cost is auto-estimated from these rates when not provided in events.")

st.sidebar.caption("LLM Observability · Set LLM_OBS_API_URL for remote API")
