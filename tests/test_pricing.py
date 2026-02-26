"""Unit tests for pricing module."""
import pytest

from src.pricing import estimate_cost, get_pricing_table, MODEL_PRICING


class TestEstimateCost:
    """Tests for estimate_cost()."""

    def test_known_model_exact(self):
        assert estimate_cost("gpt-4o", 1000, 500) == pytest.approx(0.0125)  # 1*0.005 + 0.5*0.015

    def test_known_model_case_insensitive(self):
        assert estimate_cost("GPT-4O", 1000, 0) == pytest.approx(0.005)
        assert estimate_cost("claude-3-haiku", 1000, 1000) == pytest.approx(0.0015)

    def test_gpt4o_mini_before_gpt4o(self):
        # gpt-4o-mini must match as mini, not gpt-4o
        mini_cost = estimate_cost("gpt-4o-mini", 1000, 1000)
        gpt4o_cost = estimate_cost("gpt-4o", 1000, 1000)
        assert mini_cost is not None and gpt4o_cost is not None
        assert mini_cost < gpt4o_cost

    def test_fuzzy_match_versioned_model(self):
        # e.g. gpt-4o-2024-08-06 should match gpt-4o
        c = estimate_cost("gpt-4o-2024-08-06", 1000, 500)
        assert c is not None
        assert c == pytest.approx(0.0125)

    def test_unknown_model_returns_none(self):
        assert estimate_cost("unknown-model-xyz", 100, 50) is None

    def test_zero_tokens(self):
        assert estimate_cost("gpt-4o", 0, 0) == 0.0

    def test_strip_whitespace(self):
        assert estimate_cost("  gpt-4o  ", 1000, 0) == pytest.approx(0.005)


class TestGetPricingTable:
    """Tests for get_pricing_table()."""

    def test_returns_list(self):
        table = get_pricing_table()
        assert isinstance(table, list)

    def test_has_all_models(self):
        table = get_pricing_table()
        assert len(table) == len(MODEL_PRICING)

    def test_each_row_has_keys(self):
        table = get_pricing_table()
        for row in table:
            assert "model" in row
            assert "input_per_1k_usd" in row
            assert "output_per_1k_usd" in row

    def test_sorted_by_model(self):
        table = get_pricing_table()
        models = [r["model"] for r in table]
        assert models == sorted(models)
