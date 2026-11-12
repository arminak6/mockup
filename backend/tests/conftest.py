import json

import pytest


@pytest.fixture(autouse=True)
def fake_aws_file(tmp_path, monkeypatch):
    credentials = tmp_path / "aws.json"
    credentials.write_text(json.dumps({
        "aws_access_key_id": "test-access-key", "aws_secret_access_key": "test-secret-key",
        "aws_session_token": "test-session", "region_name": "eu-central-1",
    }), encoding="utf-8")
    monkeypatch.setenv("AWS_CREDENTIALS_FILE", str(credentials))
    monkeypatch.delenv("AWS_REGION", raising=False)
    for name in ("SONNET", "OPUS", "HAIKU", "FABLE"):
        monkeypatch.delenv(f"BEDROCK_{name}_REGION", raising=False)
        monkeypatch.delenv(f"BEDROCK_{name}_PROFILE_ID", raising=False)
    monkeypatch.setenv("BEDROCK_MAX_TOKENS", "16000")
    monkeypatch.setenv("BEDROCK_TIMEOUT_SECONDS", "180")
    monkeypatch.setenv("BEDROCK_EFFORT", "medium")
    return credentials
