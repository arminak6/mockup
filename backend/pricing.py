"""Standard-rate estimates, not an AWS invoice or a live pricing lookup.

Rates checked 2026-11-11 against:
https://platform.claude.com/docs/en/about-claude/pricing
https://aws.amazon.com/bedrock/pricing/
Claude geographic profiles carry a 10% premium over global rates.
Nova Lite uses rates for the Bedrock source region.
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
NOVA_RATES_AS_OF = "2026-11-20"
NOVA_LITE_RATES = {
    "eu-central-1": (Decimal("0.078"), Decimal("0.312")),
    "eu-north-1": (Decimal("0.065"), Decimal("0.260")),
    "eu-south-1": (Decimal("0.096"), Decimal("0.384")),
    "eu-south-2": (Decimal("0.066"), Decimal("0.264")),
    "eu-west-1": (Decimal("0.069"), Decimal("0.276")),
    "eu-west-3": (Decimal("0.088"), Decimal("0.352")),
    "us-east-1": (Decimal("0.060"), Decimal("0.240")),
    "us-east-2": (Decimal("0.060"), Decimal("0.240")),
    "us-west-2": (Decimal("0.060"), Decimal("0.240")),
}


def estimate_cost(model: str, usage: dict, profile: str, *, region: str = "") -> dict | None:
    tokens = [usage.get("inputTokens"), usage.get("outputTokens")]
    if any(type(count) is not int or count < 0 for count in tokens):
        return None
    if any(usage.get(name, 0) != 0 for name in ("cacheReadInputTokens", "cacheWriteInputTokens")):
        return None
    if model == "nova-lite":
        rates = NOVA_LITE_RATES.get(region)
        if rates is None:
            return None
        input_rate, output_rate = rates
        rates_as_of = NOVA_RATES_AS_OF
    else:
        rates = BASE_RATES_PER_MILLION.get(model)
        if rates is None:
            return None
        if model == "haiku-5.5" and tokens[0] > 100_000:
            rates = (Decimal("0.50"), Decimal("2.50"))
        multiplier = Decimal("1.00") if profile.startswith("global.") else Decimal("1.10")
        input_rate, output_rate = (rate * multiplier for rate in rates)
        rates_as_of = RATES_AS_OF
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
        "rates_as_of": rates_as_of,
    }
