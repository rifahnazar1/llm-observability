"""
Built-in model pricing (USD per 1K tokens) for cost estimation when not provided.
Source: provider docs (as of 2024); update as needed.
"""
from typing import Any

# (input_per_1k, output_per_1k) USD
MODEL_PRICING: dict[str, tuple[float, float]] = {
    # OpenAI
    "gpt-4o": (0.005, 0.015),
    "gpt-4o-mini": (0.00015, 0.0006),
    "gpt-4-turbo": (0.01, 0.03),
    "gpt-4": (0.03, 0.06),
    "gpt-3.5-turbo": (0.0005, 0.0015),
    # Anthropic
    "claude-3-5-sonnet": (0.003, 0.015),
    "claude-3-5-haiku": (0.0008, 0.004),
    "claude-3-opus": (0.015, 0.075),
    "claude-3-sonnet": (0.003, 0.015),
    "claude-3-haiku": (0.00025, 0.00125),
    # Google
    "gemini-1.5-pro": (0.00125, 0.005),
    "gemini-1.5-flash": (0.000075, 0.0003),
    "gemini-1.0-pro": (0.0005, 0.0015),
}


def estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float | None:
    """Estimate cost in USD. Returns None if model unknown."""
    key = model.lower().strip()
    # Match longest prefix first (e.g. gpt-4o-mini before gpt-4o)
    for prefix in sorted(MODEL_PRICING.keys(), key=len, reverse=True):
        if key == prefix or key.startswith(prefix + "-"):
            in_p, out_p = MODEL_PRICING[prefix]
            return (prompt_tokens * in_p + completion_tokens * out_p) / 1000
    return None


def get_pricing_table() -> list[dict[str, Any]]:
    """Return pricing table for dashboard."""
    return [
        {"model": m, "input_per_1k_usd": round(p[0], 6), "output_per_1k_usd": round(p[1], 6)}
        for m, p in sorted(MODEL_PRICING.items())
    ]
