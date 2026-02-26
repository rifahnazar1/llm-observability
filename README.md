# LLM Observability

**Observability for LLM API usage** — ingest calls, track cost, latency, and usage per app/user/model. Auto-estimates cost from built-in model pricing when not provided. Includes trends, projections, drill-down, and a polished dashboard.

---

## Features

| Feature | Description |
|---------|-------------|
| **Ingest API** | Single and batch event ingestion; cost auto-estimated from model pricing when omitted |
| **Dashboard** | Dark theme, KPI cards with trend indicators (vs previous period), Plotly charts |
| **Cost projection** | Daily average and projected monthly spend |
| **Period comparison** | Current vs previous period deltas for requests, tokens, cost |
| **P95 latency** | Percentile latency for SLO monitoring |
| **Breakdown** | By app, user, model — tables + pie/bar charts |
| **Token efficiency** | Tokens per request, cost per 1K tokens by model |
| **Drill-down** | Recent events table for debugging |
| **Model pricing** | Built-in pricing for OpenAI, Anthropic, Google models; expandable |
| **Python SDK** | Drop-in client for easy integration |

---

## Quick start

```bash
cd llm-observability
pip install -r requirements.txt
```

**Run tests**
```bash
pytest tests/ -v
```

**Terminal 1 — API**
```bash
python run_api.py
```
- API: http://localhost:8000  
- Docs: http://localhost:8000/docs (root redirects here)

**Terminal 2 — Seed sample data**
```bash
python scripts/seed_sample_data.py
```

**Terminal 3 — Dashboard**
```bash
streamlit run dashboard.py
```
- Dashboard: http://localhost:8501

---

## Ingesting events

### Via API

**Single event**
```bash
curl -X POST http://localhost:8000/v1/events \
  -H "Content-Type: application/json" \
  -d '{
    "app_id": "my-app",
    "user_id": "user_123",
    "model": "gpt-4o",
    "prompt_tokens": 100,
    "completion_tokens": 50,
    "latency_ms": 1200,
    "cost_usd": 0.002
  }'
```

**Batch**
```bash
curl -X POST http://localhost:8000/v1/events/batch \
  -H "Content-Type: application/json" \
  -d '{"events": [{"app_id": "my-app", "model": "gpt-4o-mini", "prompt_tokens": 50, "completion_tokens": 20}]}'
```

`cost_usd` is optional — it will be estimated from built-in model pricing if omitted.

### Via Python SDK

```python
from sdk import LLMObsClient

client = LLMObsClient(base_url="http://localhost:8000")

# After each LLM call:
client.track(
    app_id="my-chatbot",
    user_id=current_user_id,
    model="gpt-4o",
    prompt_tokens=response.usage.prompt_tokens,
    completion_tokens=response.usage.completion_tokens,
    latency_ms=elapsed_ms,
    cost_usd=0.002,  # optional; auto-estimated if omitted
)
```

**OpenAI helper**
```python
from sdk import LLMObsClient, track_openai_call

client = LLMObsClient()
response = openai.chat.completions.create(...)
track_openai_call(client, response, app_id="my-app", latency_ms=1200)
```

**Buffered (batch) mode**
```python
client.track_buffered(app_id="x", model="gpt-4o", prompt_tokens=100, completion_tokens=50)
# ... more calls ...
client.flush()  # or auto-flush when buffer reaches 10
```

---

## API endpoints

| Endpoint | Description |
|----------|-------------|
| `GET /` | Redirects to `/docs` |
| `POST /v1/events` | Ingest single event |
| `POST /v1/events/batch` | Ingest batch |
| `GET /v1/usage` | Aggregated usage (group by app/user/model) |
| `GET /v1/timeseries` | Usage over time (bucketed) |
| `GET /v1/summary` | KPIs + comparison + projection + P95 |
| `GET /v1/events` | Recent events (drill-down) |
| `GET /v1/projection` | Cost projection |
| `GET /v1/pricing` | Built-in model pricing table |
| `GET /v1/filters` | Distinct app_id, user_id, model |
| `GET /health` | Health check |

---

## Config

| Env | Default | Description |
|-----|---------|-------------|
| `LLM_OBS_DATA_DIR` | project dir | Directory for SQLite DB |
| `LLM_OBS_REDACT_PROMPTS` | false | Redact prompt/completion previews in DB |
| `LLM_OBS_API_KEY` | (unset) | When set, **ingest** endpoints require `X-API-Key` or `Authorization: Bearer <key>` |
| `LLM_OBS_API_URL` | http://localhost:8000 | API URL for dashboard |

### Optional API key

If you set `LLM_OBS_API_KEY`, only **POST /v1/events** and **POST /v1/events/batch** require auth. All GET endpoints (usage, dashboard, etc.) stay open.

- **Header:** `X-API-Key: <your-key>`
- Or: `Authorization: Bearer <your-key>` (SDK uses this)

Example with curl:
```bash
export LLM_OBS_API_KEY=my-secret-key
# when starting the API, then:
curl -X POST http://localhost:8000/v1/events \
  -H "X-API-Key: my-secret-key" \
  -H "Content-Type: application/json" \
  -d '{"app_id":"my-app","model":"gpt-4o","prompt_tokens":100,"completion_tokens":50}'
```

With the Python SDK: `LLMObsClient(base_url="...", api_key="my-secret-key")`.

---

## Project layout

```
llm-observability/
├── src/
│   ├── api.py        # FastAPI app
│   ├── config.py
│   ├── db.py         # SQLAlchemy, aggregates, comparison, projection
│   ├── pricing.py    # Model pricing, cost estimation
│   └── schema.py
├── sdk/
│   └── llm_obs_client.py   # Python client
├── scripts/
│   └── seed_sample_data.py
├── dashboard.py      # Streamlit dashboard
├── run_api.py
├── requirements.txt
└── README.md
```

---

## What else you could add

| Thing | Why |
|-------|-----|
| **CI (e.g. GitHub Actions)** | Run `pytest tests/` on every push so the repo shows a green check. |
| **Env-based config** | Already have `LLM_OBS_DATA_DIR`, `LLM_OBS_REDACT_PROMPTS`, `LLM_OBS_API_KEY`. |

---

## CV one-liner

*"LLM Observability: ingest API, auto cost estimation, dashboard with trends and projections, optional API key auth, Python SDK, and pytest."*

---

*Built with Python, FastAPI, Streamlit, and SQLite.*
