from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class LLMCallEvent(BaseModel):
    """Payload for ingesting a single LLM API call."""

    app_id: str = Field(..., description="Application or service identifier")
    user_id: Optional[str] = Field(None, description="User or session identifier")
    model: str = Field(..., description="Model name (e.g. gpt-4, claude-3-opus)")
    prompt_tokens: int = Field(..., ge=0)
    completion_tokens: int = Field(..., ge=0)
    total_tokens: Optional[int] = Field(None, ge=0)
    latency_ms: Optional[float] = Field(None, ge=0, description="Request latency in milliseconds")
    cost_usd: Optional[float] = Field(None, ge=0, description="Estimated or actual cost in USD")
    prompt_preview: Optional[str] = Field(None, max_length=2000, description="Optional prompt snippet (redacted if configured)")
    completion_preview: Optional[str] = Field(None, max_length=2000, description="Optional completion snippet (redacted if configured)")
    metadata: Optional[dict] = Field(None, description="Extra key-value metadata")

    @property
    def total_tokens_computed(self) -> int:
        return self.total_tokens if self.total_tokens is not None else self.prompt_tokens + self.completion_tokens


class LLMCallEventBatch(BaseModel):
    """Batch of events for bulk ingest."""

    events: list[LLMCallEvent]


class UsageSummary(BaseModel):
    """Aggregated usage for dashboard."""

    app_id: Optional[str] = None
    user_id: Optional[str] = None
    model: Optional[str] = None
    total_requests: int
    total_prompt_tokens: int
    total_completion_tokens: int
    total_tokens: int
    total_cost_usd: Optional[float] = None
    avg_latency_ms: Optional[float] = None
    period_start: Optional[datetime] = None
    period_end: Optional[datetime] = None
