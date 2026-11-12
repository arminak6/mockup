"""Backend configuration. Credential values must never enter logs or responses."""

from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re


class ConfigurationError(Exception):
    pass


@dataclass(frozen=True)
class AwsCredentials:
    region: str
    access_key: str = field(repr=False)
    secret_key: str = field(repr=False)
    session_token: str | None = field(default=None, repr=False)


def load_credentials() -> AwsCredentials:
    default_path = Path(__file__).resolve().parents[1] / "aws_credentials.json"
    credential_path = Path(os.getenv("AWS_CREDENTIALS_FILE", str(default_path)))
    try:
        data = json.loads(credential_path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        raise ConfigurationError("The backend cannot read a valid AWS credential file.") from None
    if not isinstance(data, dict):
        raise ConfigurationError("The AWS credential file must contain a JSON object.")

    def pick(*keys):
        return next((data[key].strip() for key in keys if isinstance(data.get(key), str) and data[key].strip()), None)

    access_key = pick("aws_access_key_id", "AWS_ACCESS_KEY_ID", "AccessKeyId")
    secret_key = pick("aws_secret_access_key", "AWS_SECRET_ACCESS_KEY", "SecretAccessKey")
    region = os.getenv("AWS_REGION") or pick("region_name", "region", "aws_region", "AWS_REGION", "AWS_DEFAULT_REGION")
    if not access_key or not secret_key or not region or not re.fullmatch(r"[a-z]{2}(?:-[a-z]+)+-[0-9]+", region):
        raise ConfigurationError("The AWS credential file needs an access key, secret key, and valid region.")
    return AwsCredentials(
        region=region,
        access_key=access_key,
        secret_key=secret_key,
        session_token=pick("aws_session_token", "AWS_SESSION_TOKEN", "SessionToken"),
    )


def positive_integer(name: str, default: int, maximum: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
        if not 1 <= value <= maximum:
            raise ValueError
        return value
    except ValueError:
        raise ConfigurationError(f"{name} must be between 1 and {maximum}.") from None
