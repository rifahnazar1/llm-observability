"""
LLM Observability Python SDK — drop-in client for tracking LLM calls.

Usage:
    from llm_obs_client import LLMObsClient

    client = LLMObsClient(base_url="http://localhost:8000")
    client.track(
        app_id="my-chatbot",
        user_id="user_123",
        model="gpt-4o",
        prompt_tokens=100,
        completion_tokens=50,
        latency_ms=1200,
        cost_usd=0.002,  # optional; auto-estimated if omitted
    )
"""
from __future__ import annotations

import time
from typing import Any

import requests


class LLMObsClient:
    """Client for ingesting LLM call events to the observability API."""

    def __init__(self, base_url: str = "http://localhost:8000", api_key: str | None = None):
        """
        base_url: API root (e.g. http://localhost:8000).
        api_key: If the server has LLM_OBS_API_KEY set, pass the same key here (sent as Authorization: Bearer).
        """
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self._session = requests.Session()
        self._buffer: list[dict[str, Any]] = []
        self._buffer_size = 10

    def _headers(self) -> dict[str, str]:
        h = {"Content-Type": "application/json"}
        if self.api_key:
            h["Authorization"] = f"Bearer {self.api_key}"
        return h

    def track(
        self,
        app_id: str,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        user_id: str | None = None,
        latency_ms: float | None = None,
        cost_usd: float | None = None,
        prompt_preview: str | None = None,
        completion_preview: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> bool:
        """Send a single event. Returns True on success, False on failure (non-blocking)."""
        payload = {
            "app_id": app_id,
            "model": model,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
        }
        if user_id is not None:
            payload["user_id"] = user_id
        if latency_ms is not None:
            payload["latency_ms"] = latency_ms
        if cost_usd is not None:
            payload["cost_usd"] = cost_usd
        if prompt_preview is not None:
            payload["prompt_preview"] = prompt_preview[:2000]
        if completion_preview is not None:
            payload["completion_preview"] = completion_preview[:2000]
        if metadata is not None:
            payload["metadata"] = metadata

        try:
            r = self._session.post(
                f"{self.base_url}/v1/events",
                json=payload,
                headers=self._headers(),
                timeout=5,
            )
            return r.status_code in (200, 201)
        except Exception:
            return False

    def track_buffered(
        self,
        app_id: str,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        **kwargs: Any,
    ) -> None:
        """Buffer events and flush when buffer is full (batch ingest)."""
        self._buffer.append(
            {
                "app_id": app_id,
                "model": model,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                **kwargs,
            }
        )
        if len(self._buffer) >= self._buffer_size:
            self.flush()

    def flush(self) -> bool:
        """Flush buffered events. Returns True on success."""
        if not self._buffer:
            return True
        payload = {"events": self._buffer}
        self._buffer = []
        try:
            r = self._session.post(
                f"{self.base_url}/v1/events/batch",
                json=payload,
                headers=self._headers(),
                timeout=10,
            )
            return r.status_code in (200, 201)
        except Exception:
            return False


def track_openai_call(
    client: LLMObsClient,
    response: Any,
    app_id: str,
    user_id: str | None = None,
    latency_ms: float | None = None,
) -> bool:
    """Helper: track an OpenAI API response. Pass the completion object."""
    usage = getattr(response, "usage", None)
    if usage is None:
        return False
    model = getattr(response, "model", "unknown")
    return client.track(
        app_id=app_id,
        user_id=user_id,
        model=model,
        prompt_tokens=getattr(usage, "prompt_tokens", 0),
        completion_tokens=getattr(usage, "completion_tokens", 0),
        latency_ms=latency_ms,
    )
