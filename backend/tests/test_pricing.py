from decimal import Decimal

import pytest

from backend.pricing import estimate_cost


@pytest.mark.parametrize("model,profile,total", [
    ("sonnet-5.5", "eu.anthropic.claude-sonnet-5-5", "0.02420000"),
    ("sonnet-5.5", "global.anthropic.claude-sonnet-5-5", "0.02200000"),
    ("opus-5.5", "eu.anthropic.claude-opus-5-5", "0.04840000"),
    ("haiku-5.5", "eu.anthropic.claude-haiku-5-5", "0.00121000"),
    ("fable-5.2", "global.anthropic.claude-fable-5-2", "0.08800000"),
])
def test_standard_token_and_routing_estimate(model, profile, total):
    cost = estimate_cost(model, {"inputTokens": 1000, "outputTokens": 2000}, profile)
    assert cost["total_usd"] == total
    assert Decimal(cost["input_usd"]) + Decimal(cost["output_usd"]) == Decimal(total)
    assert cost["currency"] == "USD"
    assert cost["is_estimate"] is True


@pytest.mark.parametrize("usage", [{}, {"inputTokens": 1}, {"inputTokens": -1, "outputTokens": 10}, {"inputTokens": True, "outputTokens": 10}, {"inputTokens": 1000, "outputTokens": 2000, "cacheReadInputTokens": 100}])
def test_incomplete_or_unsupported_usage_is_not_reported_as_free(usage):
    assert estimate_cost("sonnet-5.5", usage, "eu.anthropic.claude-sonnet-5-5") is None


def test_haiku_long_context_tier_boundary():
    profile = "global.anthropic.claude-haiku-5-5"
    short = estimate_cost("haiku-5.5", {"inputTokens": 100000, "outputTokens": 2000}, profile)
    long = estimate_cost("haiku-5.5", {"inputTokens": 100001, "outputTokens": 2000}, profile)
    assert short["total_usd"] == "0.01100000"
    assert long["total_usd"] == "0.05500050"
