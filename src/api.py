from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from .config import API_KEY, REDACT_PROMPTS
from .db import (
    get_session,
    get_distinct_values,
    get_percentile_latency,
    get_period_comparison,
    get_recent_events,
    get_time_series,
    get_usage_aggregates,
    get_cost_projection,
    store_event,
)
from .pricing import get_pricing_table
from .schema import LLMCallEvent, LLMCallEventBatch

app = FastAPI(
    title="LLM Observability",
    description="Ingest LLM API calls and query usage, cost, latency, trends, and projections.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)


def verify_api_key(
    x_api_key: str | None = Header(None, alias="X-API-Key"),
    authorization: str | None = Header(None),
):
    """When API_KEY is set, require X-API-Key or Authorization: Bearer <key>. Otherwise no check."""
    if API_KEY is None:
        return
    key_ok = x_api_key == API_KEY
    if not key_ok and authorization:
        parts = authorization.split()
        if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1] == API_KEY:
            key_ok = True
    if not key_ok:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


@app.get("/", include_in_schema=False)
def root():
    """Redirect root to API docs."""
    return RedirectResponse(url="/docs", status_code=302)


@app.post("/v1/events", status_code=201)
def ingest_event(
    event: LLMCallEvent,
    session: Session = Depends(get_session),
    _: None = Depends(verify_api_key),
):
    """Ingest a single LLM call event. Cost is auto-estimated from model pricing if not provided. Requires X-API-Key when LLM_OBS_API_KEY is set."""
    store_event(session, event, redact=REDACT_PROMPTS)
    return {"status": "ok"}


@app.post("/v1/events/batch", status_code=201)
def ingest_batch(
    batch: LLMCallEventBatch,
    session: Session = Depends(get_session),
    _: None = Depends(verify_api_key),
):
    """Ingest multiple events at once. Requires X-API-Key when LLM_OBS_API_KEY is set."""
    for event in batch.events:
        store_event(session, event, redact=REDACT_PROMPTS)
    return {"status": "ok", "count": len(batch.events)}


@app.get("/v1/usage")
def usage(
    session: Session = Depends(get_session),
    group_by: Literal["app_id", "user_id", "model"] = Query("app_id"),
    app_id: str | None = Query(None),
    user_id: str | None = Query(None),
    model: str | None = Query(None),
    start: datetime | None = Query(None),
    end: datetime | None = Query(None),
    days: int | None = Query(None, description="Shortcut: last N days"),
):
    """Aggregated usage by app, user, or model."""
    if days is not None:
        end = end or datetime.now(timezone.utc)
        start = (end or datetime.now(timezone.utc)) - timedelta(days=days)
    return get_usage_aggregates(session, app_id=app_id, user_id=user_id, model=model, start=start, end=end, group_by=group_by)


@app.get("/v1/timeseries")
def timeseries(
    session: Session = Depends(get_session),
    app_id: str | None = Query(None),
    user_id: str | None = Query(None),
    model: str | None = Query(None),
    start: datetime | None = Query(None),
    end: datetime | None = Query(None),
    days: int = Query(7, ge=1, le=365),
    bucket_hours: int = Query(24, ge=1, le=168),
):
    """Usage over time (bucketed) for charts."""
    end = end or datetime.now(timezone.utc)
    start = start or (end - timedelta(days=days))
    return get_time_series(
        session, app_id=app_id, user_id=user_id, model=model, start=start, end=end, bucket_hours=bucket_hours
    )


@app.get("/v1/summary")
def summary(
    session: Session = Depends(get_session),
    app_id: str | None = Query(None),
    user_id: str | None = Query(None),
    model: str | None = Query(None),
    days: int = Query(7, ge=1, le=90),
):
    """KPIs + period comparison (current vs previous) + P95 latency."""
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=days)
    usage_rows = get_usage_aggregates(session, app_id=app_id, user_id=user_id, model=model, start=start, end=end, group_by="app_id")
    total_requests = sum(r["total_requests"] for r in usage_rows)
    total_tokens = sum(r["total_tokens"] for r in usage_rows)
    total_cost = sum(r["total_cost_usd"] or 0 for r in usage_rows)
    avg_latency = None
    if usage_rows:
        latencies = [r["avg_latency_ms"] for r in usage_rows if r.get("avg_latency_ms") is not None]
        avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else None

    p95 = get_percentile_latency(session, 95, app_id=app_id, user_id=user_id, model=model, start=start, end=end)
    comparison = get_period_comparison(session, days, app_id=app_id, user_id=user_id, model=model)
    projection = get_cost_projection(session, days, app_id=app_id, user_id=user_id, model=model)

    return {
        "period_days": days,
        "total_requests": total_requests,
        "total_tokens": total_tokens,
        "total_cost_usd": round(total_cost, 4),
        "avg_latency_ms": avg_latency,
        "p95_latency_ms": p95,
        "comparison": comparison,
        "projection": projection,
    }


@app.get("/v1/events")
def events(
    session: Session = Depends(get_session),
    limit: int = Query(50, ge=1, le=500),
    app_id: str | None = Query(None),
    user_id: str | None = Query(None),
    model: str | None = Query(None),
    days: int = Query(7, ge=1, le=90),
):
    """Recent events for drill-down."""
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=days)
    # Use naive datetimes for SQLite compatibility
    start_naive = start.replace(tzinfo=None) if start.tzinfo else start
    end_naive = end.replace(tzinfo=None) if end.tzinfo else end
    return get_recent_events(session, limit=limit, app_id=app_id, user_id=user_id, model=model, start=start_naive, end=end_naive)


@app.get("/v1/projection")
def projection(
    session: Session = Depends(get_session),
    app_id: str | None = Query(None),
    user_id: str | None = Query(None),
    model: str | None = Query(None),
    days: int = Query(7, ge=1, le=90),
):
    """Cost projection: daily avg and estimated monthly spend."""
    return get_cost_projection(session, days=days, app_id=app_id, user_id=user_id, model=model)


@app.get("/v1/pricing")
def pricing():
    """Built-in model pricing table (USD per 1K tokens)."""
    return {"models": get_pricing_table()}


@app.get("/v1/filters")
def filters(session: Session = Depends(get_session)):
    """Distinct app_id, user_id, model for dashboard filters."""
    return {
        "app_ids": get_distinct_values(session, "app_id"),
        "user_ids": get_distinct_values(session, "user_id"),
        "models": get_distinct_values(session, "model"),
    }


@app.get("/health")
def health():
    return {"status": "ok", "version": "1.0.0"}
