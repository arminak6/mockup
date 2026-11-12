"""Server-owned allowlist. Users choose a key, never an arbitrary AWS model ID."""

from dataclasses import dataclass
import os
import re
from typing import Literal

from backend.config import ConfigurationError


ModelKey = Literal["sonnet-5.5", "opus-5.5", "haiku-5.5", "fable-5.2"]


@dataclass(frozen=True)
class ModelSpec:
    key: ModelKey
    name: str
    foundation_id: str
    global_only: bool = False

    def route(self, default_region: str) -> tuple[str, str]:
        variable = self.key.split("-")[0].upper()
        region = os.getenv(f"BEDROCK_{variable}_REGION") or default_region
        if self.global_only:
            prefix = "global"
        elif region.startswith("eu-"):
            prefix = "eu"
        elif region.startswith("us-"):
            prefix = "us"
        else:
            prefix = "global"
        profile = os.getenv(f"BEDROCK_{variable}_PROFILE_ID") or f"{prefix}.{self.foundation_id}"
        if not re.fullmatch(r"[a-z]{2}(?:-[a-z]+)+-[0-9]+", region):
            raise ConfigurationError(f"The region configured for {self.name} is invalid.")
        if profile not in {f"{scope}.{self.foundation_id}" for scope in ("eu", "us", "global", "au", "jp", "ca")}:
            raise ConfigurationError(f"The inference profile configured for {self.name} must reference that same model.")
        return region, profile


MODELS = {
    spec.key: spec for spec in (
        ModelSpec("sonnet-5.5", "Claude Sonnet 5.5", "anthropic.claude-sonnet-5-5"),
        ModelSpec("opus-5.5", "Claude Opus 5.5", "anthropic.claude-opus-5-5"),
        ModelSpec("haiku-5.5", "Claude Haiku 5.5", "anthropic.claude-haiku-5-5"),
        ModelSpec("fable-5.2", "Claude Fable 5.2", "anthropic.claude-fable-5-2", global_only=True),
    )
}
