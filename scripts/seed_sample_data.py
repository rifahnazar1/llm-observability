#!/usr/bin/env python3
"""Seed the database with sample LLM call events for testing the dashboard."""
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

# Add project root so we can import src
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests

API = "http://localhost:8000"

MODELS = [
    ("gpt-4o", 0.005, 0.015),
    ("gpt-4o-mini", 0.00015, 0.0006),
    ("claude-3-5-sonnet", 0.003, 0.015),
    ("claude-3-haiku", 0.00025, 0.00125),
]
APPS = ["support-bot", "rag-api", "code-assistant", "internal-chat"]
USERS = ["user_1", "user_2", "user_3", "user_4", "user_5", None]


def main():
    print("Seeding sample data to", API)
    events = []
    base_time = datetime.utcnow() - timedelta(days=7)
    for i in range(200):
        model_name, inp_price, out_price = random.choice(MODELS)
        pt = random.randint(50, 2000)
        ct = random.randint(20, 1500)
        cost = (pt * inp_price + ct * out_price) / 1000
        ts = base_time + timedelta(seconds=random.randint(0, 7 * 24 * 3600))
        events.append({
            "app_id": random.choice(APPS),
            "user_id": random.choice(USERS),
            "model": model_name,
            "prompt_tokens": pt,
            "completion_tokens": ct,
            "latency_ms": round(random.uniform(200, 3000), 2),
            "cost_usd": round(cost, 6),
            "prompt_preview": "Sample prompt..." if random.random() > 0.7 else None,
            "completion_preview": "Sample completion..." if random.random() > 0.7 else None,
        })
    r = requests.post(f"{API}/v1/events/batch", json={"events": events}, timeout=10)
    r.raise_for_status()
    print("Inserted", r.json().get("count", 0), "events. Open the dashboard to view.")


if __name__ == "__main__":
    main()
