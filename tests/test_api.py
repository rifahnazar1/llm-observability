"""API and integration tests using FastAPI TestClient."""
import pytest
from fastapi.testclient import TestClient

from src.api import app

client = TestClient(app)


class TestHealthAndRoot:
    """Basic endpoints that do not require DB state."""

    def test_health_returns_200(self):
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

    def test_root_redirects_to_docs(self):
        r = client.get("/", follow_redirects=False)
        assert r.status_code == 302
        assert "docs" in r.headers.get("location", "")

    def test_pricing_returns_list(self):
        r = client.get("/v1/pricing")
        assert r.status_code == 200
        data = r.json()
        assert "models" in data
        assert isinstance(data["models"], list)
        assert len(data["models"]) > 0


class TestIngestAndQuery:
    """Integration tests: POST event then GET usage/filters."""

    def test_post_single_event_returns_201(self):
        payload = {
            "app_id": "test-app",
            "model": "gpt-4o-mini",
            "prompt_tokens": 100,
            "completion_tokens": 50,
        }
        r = client.post("/v1/events", json=payload)
        assert r.status_code == 201
        assert r.json()["status"] == "ok"

    def test_post_batch_returns_201(self):
        payload = {
            "events": [
                {"app_id": "test-app", "model": "gpt-4o", "prompt_tokens": 10, "completion_tokens": 5},
                {"app_id": "test-app", "model": "claude-3-haiku", "prompt_tokens": 20, "completion_tokens": 10},
            ]
        }
        r = client.post("/v1/events/batch", json=payload)
        assert r.status_code == 201
        assert r.json()["count"] == 2

    def test_get_usage_after_ingest(self):
        r = client.get("/v1/usage", params={"group_by": "app_id", "days": 7})
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list)
        # May be empty or have test-app from above
        if data:
            row = data[0]
            assert "app_id" in row
            assert "total_requests" in row
            assert "total_tokens" in row

    def test_get_filters_returns_keys(self):
        r = client.get("/v1/filters")
        assert r.status_code == 200
        data = r.json()
        assert "app_ids" in data
        assert "user_ids" in data
        assert "models" in data

    def test_get_summary_returns_structure(self):
        r = client.get("/v1/summary", params={"days": 7})
        assert r.status_code == 200
        data = r.json()
        assert "total_requests" in data
        assert "total_tokens" in data
        assert "total_cost_usd" in data
        assert "comparison" in data
        assert "projection" in data

    def test_get_timeseries_returns_list(self):
        r = client.get("/v1/timeseries", params={"days": 7})
        assert r.status_code == 200
        assert isinstance(r.json(), list)


class TestValidation:
    """Request validation."""

    def test_post_event_rejects_missing_required(self):
        r = client.post("/v1/events", json={"app_id": "x"})  # missing model, prompt_tokens, completion_tokens
        assert r.status_code == 422

    def test_post_event_accepts_minimal(self):
        r = client.post(
            "/v1/events",
            json={"app_id": "v", "model": "gpt-4o-mini", "prompt_tokens": 1, "completion_tokens": 1},
        )
        assert r.status_code == 201


class TestApiKeyAuth:
    """When LLM_OBS_API_KEY is set, ingest endpoints require the key."""

    def test_post_events_without_key_returns_401_when_key_configured(self, monkeypatch):
        monkeypatch.setattr("src.api.API_KEY", "secret123")
        r = client.post(
            "/v1/events",
            json={"app_id": "a", "model": "gpt-4o-mini", "prompt_tokens": 1, "completion_tokens": 1},
        )
        assert r.status_code == 401

    def test_post_events_with_x_api_key_succeeds(self, monkeypatch):
        monkeypatch.setattr("src.api.API_KEY", "secret123")
        r = client.post(
            "/v1/events",
            json={"app_id": "a", "model": "gpt-4o-mini", "prompt_tokens": 1, "completion_tokens": 1},
            headers={"X-API-Key": "secret123"},
        )
        assert r.status_code == 201

    def test_post_events_with_bearer_succeeds(self, monkeypatch):
        monkeypatch.setattr("src.api.API_KEY", "secret123")
        r = client.post(
            "/v1/events",
            json={"app_id": "a", "model": "gpt-4o-mini", "prompt_tokens": 1, "completion_tokens": 1},
            headers={"Authorization": "Bearer secret123"},
        )
        assert r.status_code == 201

    def test_post_events_wrong_key_returns_401(self, monkeypatch):
        monkeypatch.setattr("src.api.API_KEY", "secret123")
        r = client.post(
            "/v1/events",
            json={"app_id": "a", "model": "gpt-4o-mini", "prompt_tokens": 1, "completion_tokens": 1},
            headers={"X-API-Key": "wrong"},
        )
        assert r.status_code == 401
