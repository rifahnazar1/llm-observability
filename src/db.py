import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session

from .config import DATABASE_URL
from .pricing import estimate_cost
from .schema import LLMCallEvent

# Ensure data dir exists for SQLite
if DATABASE_URL.startswith("sqlite"):
    path = DATABASE_URL.replace("sqlite:///", "")
    Path(path).parent.mkdir(parents=True, exist_ok=True)


class Base(DeclarativeBase):
    pass


class LLMCallRecord(Base):
    __tablename__ = "llm_calls"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc))

    app_id: Mapped[str] = mapped_column(index=True)
    user_id: Mapped[str | None] = mapped_column(default=None, index=True)
    model: Mapped[str] = mapped_column(index=True)

    prompt_tokens: Mapped[int] = mapped_column()
    completion_tokens: Mapped[int] = mapped_column()
    total_tokens: Mapped[int] = mapped_column()
    latency_ms: Mapped[float | None] = mapped_column(default=None)
    cost_usd: Mapped[float | None] = mapped_column(default=None)

    prompt_preview: Mapped[str | None] = mapped_column(default=None)
    completion_preview: Mapped[str | None] = mapped_column(default=None)
    metadata_json: Mapped[str | None] = mapped_column(default=None)


engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {})
Base.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session


def store_event(session: Session, event: LLMCallEvent, redact: bool = False) -> LLMCallRecord:
    total = event.total_tokens_computed
    prompt_preview = event.prompt_preview
    completion_preview = event.completion_preview
    if redact:
        if event.prompt_preview:
            prompt_preview = f"[REDACTED len={len(event.prompt_preview)}]"
        if event.completion_preview:
            completion_preview = f"[REDACTED len={len(event.completion_preview)}]"

    cost = event.cost_usd
    if cost is None:
        est = estimate_cost(event.model, event.prompt_tokens, event.completion_tokens)
        cost = round(est, 6) if est is not None else None

    record = LLMCallRecord(
        app_id=event.app_id,
        user_id=event.user_id,
        model=event.model,
        prompt_tokens=event.prompt_tokens,
        completion_tokens=event.completion_tokens,
        total_tokens=total,
        latency_ms=event.latency_ms,
        cost_usd=cost,
        prompt_preview=prompt_preview,
        completion_preview=completion_preview,
        metadata_json=json.dumps(event.metadata) if event.metadata else None,
    )
    session.add(record)
    session.commit()
    session.refresh(record)
    return record


def get_usage_aggregates(
    session: Session,
    app_id: str | None = None,
    user_id: str | None = None,
    model: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    group_by: str = "app_id",  # app_id | user_id | model
) -> list[dict]:
    """Return aggregated usage for dashboard. group_by: app_id, user_id, or model."""
    col = getattr(LLMCallRecord, group_by)
    q = (
        session.query(
            col,
            func.count(LLMCallRecord.id).label("total_requests"),
            func.sum(LLMCallRecord.prompt_tokens).label("total_prompt_tokens"),
            func.sum(LLMCallRecord.completion_tokens).label("total_completion_tokens"),
            func.sum(LLMCallRecord.total_tokens).label("total_tokens"),
            func.sum(LLMCallRecord.cost_usd).label("total_cost_usd"),
            func.avg(LLMCallRecord.latency_ms).label("avg_latency_ms"),
        )
        .filter(col.isnot(None))
        .group_by(col)
    )
    if app_id is not None:
        q = q.filter(LLMCallRecord.app_id == app_id)
    if user_id is not None:
        q = q.filter(LLMCallRecord.user_id == user_id)
    if model is not None:
        q = q.filter(LLMCallRecord.model == model)
    if start is not None:
        q = q.filter(LLMCallRecord.created_at >= start)
    if end is not None:
        q = q.filter(LLMCallRecord.created_at <= end)

    rows = q.all()
    key_name = group_by
    return [
        {
            key_name: r[0],
            "total_requests": r[1],
            "total_prompt_tokens": r[2],
            "total_completion_tokens": r[3],
            "total_tokens": r[4],
            "total_cost_usd": round(r[5], 4) if r[5] is not None else None,
            "avg_latency_ms": round(r[6], 2) if r[6] is not None else None,
        }
        for r in rows
    ]


def get_time_series(
    session: Session,
    app_id: str | None = None,
    user_id: str | None = None,
    model: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    bucket_hours: int = 24,
) -> list[dict]:
    """Usage over time (bucketed by day or hour) for charts."""
    # SQLite: strftime for bucketing
    if bucket_hours >= 24:
        bucket_fmt = "%Y-%m-%d"
    else:
        bucket_fmt = "%Y-%m-%d %H:00"

    bucket = func.strftime(bucket_fmt, LLMCallRecord.created_at)
    q = (
        session.query(
            bucket.label("bucket"),
            func.count(LLMCallRecord.id).label("requests"),
            func.sum(LLMCallRecord.total_tokens).label("tokens"),
            func.sum(LLMCallRecord.cost_usd).label("cost_usd"),
            func.avg(LLMCallRecord.latency_ms).label("avg_latency_ms"),
        )
        .group_by(bucket)
        .order_by(bucket)
    )
    if app_id:
        q = q.filter(LLMCallRecord.app_id == app_id)
    if user_id:
        q = q.filter(LLMCallRecord.user_id == user_id)
    if model:
        q = q.filter(LLMCallRecord.model == model)
    if start:
        q = q.filter(LLMCallRecord.created_at >= start)
    if end:
        q = q.filter(LLMCallRecord.created_at <= end)

    return [
        {
            "bucket": r[0],
            "requests": r[1],
            "tokens": r[2],
            "cost_usd": round(r[3], 4) if r[3] is not None else None,
            "avg_latency_ms": round(r[4], 2) if r[4] is not None else None,
        }
        for r in q.all()
    ]


def get_distinct_values(session: Session, field: str) -> list[str]:
    """Distinct app_id, user_id, or model for filters."""
    col = getattr(LLMCallRecord, field)
    rows = session.query(col).filter(col.isnot(None)).distinct().order_by(col).all()
    return [r[0] for r in rows]


def get_percentile_latency(
    session: Session,
    percentile: float,
    app_id: str | None = None,
    user_id: str | None = None,
    model: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> float | None:
    """P95/P99 latency. SQLite has no percentile, so we approximate with sorted list."""
    q = session.query(LLMCallRecord.latency_ms).filter(LLMCallRecord.latency_ms.isnot(None))
    if app_id:
        q = q.filter(LLMCallRecord.app_id == app_id)
    if user_id:
        q = q.filter(LLMCallRecord.user_id == user_id)
    if model:
        q = q.filter(LLMCallRecord.model == model)
    if start:
        q = q.filter(LLMCallRecord.created_at >= start)
    if end:
        q = q.filter(LLMCallRecord.created_at <= end)
    rows = q.all()
    if not rows:
        return None
    vals = sorted(r[0] for r in rows)
    idx = int(len(vals) * percentile / 100) - 1
    idx = max(0, idx)
    return round(vals[idx], 2)


def get_period_comparison(
    session: Session,
    days: int,
    app_id: str | None = None,
    user_id: str | None = None,
    model: str | None = None,
) -> dict:
    """Current period vs previous period for trend indicators."""
    from datetime import timedelta

    end = datetime.now(timezone.utc)
    current_start = end - timedelta(days=days)
    prev_end = current_start
    prev_start = prev_end - timedelta(days=days)

    def _agg(s, e):
        rows = get_usage_aggregates(session, app_id=app_id, user_id=user_id, model=model, start=s, end=e, group_by="app_id")
        if not rows:
            return {"requests": 0, "tokens": 0, "cost_usd": 0}
        return {
            "requests": sum(r["total_requests"] for r in rows),
            "tokens": sum(r["total_tokens"] for r in rows),
            "cost_usd": sum(r["total_cost_usd"] or 0 for r in rows),
        }

    current = _agg(current_start, end)
    previous = _agg(prev_start, prev_end)
    return {
        "current": current,
        "previous": previous,
        "requests_delta_pct": _pct_delta(current["requests"], previous["requests"]),
        "tokens_delta_pct": _pct_delta(current["tokens"], previous["tokens"]),
        "cost_delta_pct": _pct_delta(current["cost_usd"], previous["cost_usd"]),
    }


def _pct_delta(current: float, previous: float) -> float | None:
    if previous == 0:
        return 100.0 if current > 0 else 0.0
    return round(((current - previous) / previous) * 100, 1)


def get_recent_events(
    session: Session,
    limit: int = 50,
    app_id: str | None = None,
    user_id: str | None = None,
    model: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> list[dict]:
    """Recent events for drill-down. Filters must be applied before limit()."""
    q = session.query(LLMCallRecord)
    if app_id:
        q = q.filter(LLMCallRecord.app_id == app_id)
    if user_id:
        q = q.filter(LLMCallRecord.user_id == user_id)
    if model:
        q = q.filter(LLMCallRecord.model == model)
    if start:
        q = q.filter(LLMCallRecord.created_at >= start)
    if end:
        q = q.filter(LLMCallRecord.created_at <= end)
    q = q.order_by(LLMCallRecord.created_at.desc()).limit(limit)
    rows = q.all()
    out = []
    for r in rows:
        created = r.created_at
        if created is None:
            created_str = None
        elif hasattr(created, "isoformat"):
            created_str = created.isoformat()
        else:
            created_str = str(created)
        cost = r.cost_usd
        if cost is not None:
            try:
                cost = round(float(cost), 6)
            except (TypeError, ValueError):
                cost = None
        try:
            lat = float(r.latency_ms) if r.latency_ms is not None else None
        except (TypeError, ValueError):
            lat = None
        out.append({
            "id": r.id,
            "created_at": created_str,
            "app_id": r.app_id,
            "user_id": r.user_id,
            "model": r.model,
            "prompt_tokens": r.prompt_tokens,
            "completion_tokens": r.completion_tokens,
            "total_tokens": r.total_tokens,
            "latency_ms": lat,
            "cost_usd": cost,
        })
    return out


def get_cost_projection(
    session: Session,
    days: int = 7,
    app_id: str | None = None,
    user_id: str | None = None,
    model: str | None = None,
) -> dict:
    """Project monthly cost based on recent daily average."""
    from datetime import timedelta

    end = datetime.now(timezone.utc)
    start = end - timedelta(days=days)
    rows = get_usage_aggregates(session, app_id=app_id, user_id=user_id, model=model, start=start, end=end, group_by="app_id")
    total_cost = sum(r["total_cost_usd"] or 0 for r in rows)
    daily_avg = total_cost / days if days > 0 else 0
    monthly_projected = daily_avg * 30
    return {
        "period_days": days,
        "period_cost_usd": round(total_cost, 4),
        "daily_avg_usd": round(daily_avg, 4),
        "monthly_projected_usd": round(monthly_projected, 2),
    }
