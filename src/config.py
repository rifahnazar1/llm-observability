import os
from pathlib import Path

# SQLite DB path (default: same dir as project)
DATA_DIR = Path(os.environ.get("LLM_OBS_DATA_DIR", Path(__file__).resolve().parent.parent))
DATABASE_URL = f"sqlite:///{DATA_DIR / 'llm_observability.db'}"

# Optional: redact prompt/completion in storage (keep only length/hash for debugging)
REDACT_PROMPTS = os.environ.get("LLM_OBS_REDACT_PROMPTS", "false").lower() in ("1", "true", "yes")

# Optional: require X-API-Key header on ingest endpoints (POST /v1/events, POST /v1/events/batch)
# When set, requests must include header: X-API-Key: <value>
API_KEY = os.environ.get("LLM_OBS_API_KEY")  # None = no auth
