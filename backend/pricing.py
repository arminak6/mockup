"""Standard-rate estimates, not an AWS invoice or a live pricing lookup.

Rates checked 2026-11-11 against:
https://platform.claude.com/docs/en/about-claude/pricing
https://aws.amazon.com/bedrock/pricing/
Regional/geographic Bedrock profiles carry a 10% premium over global rates.
Refresh this table when published prices change. No prompt caching or fast mode
is requested by this application; unknown/cache usage returns no estimate.
"""

from decimal import Decimal


RATES_AS_OF = "2026-11-11"
BASE_RATES_PER_MILLION = {
    "sonnet-5.5": (Decimal("2.00"), Decimal("10.00")),
    "opus-5.5": (Decimal("4.00"), Decimal("20.00")),
    "haiku-5.5": (Decimal("0.10"), Decimal("0.50")),
    "fable-5.2": (Decimal("8.00"), Decimal("40.00")),
}


def estimate_cost(model: str, usage: dict, profile: str) -> dict | None:
    tokens = [usage.get("inputTokens"), usage.get("outputTokens")]
    if any(type(count) is not int or count < 0 for count in tokens):
        return None
    if any(usage.get(name, 0) != 0 for name in ("cacheReadInputTokens", "cacheWriteInputTokens")):
        return None
    rates = BASE_RATES_PER_MILLION.get(model)
    if rates is None:
        return None
    if model == "haiku-5.5" and tokens[0] > 100_000:
        rates = (Decimal("0.50"), Decimal("2.50"))
    multiplier = Decimal("1.00") if profile.startswith("global.") else Decimal("1.10")
    input_rate, output_rate = (rate * multiplier for rate in rates)
    input_cost = Decimal(tokens[0]) * input_rate / 1_000_000
    output_cost = Decimal(tokens[1]) * output_rate / 1_000_000

    def money(value):
        return format(value.quantize(Decimal("0.00000001")), "f")

    return {
        "currency": "USD", "is_estimate": True,
        "input_usd": money(input_cost), "output_usd": money(output_cost),
        "total_usd": money(input_cost + output_cost),
        "input_rate_per_million": format(input_rate, ".4f"),
        "output_rate_per_million": format(output_rate, ".4f"),
        "rates_as_of": RATES_AS_OF,
    }
