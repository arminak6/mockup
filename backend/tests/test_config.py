import pytest

from backend.config import ConfigurationError, load_credentials


def test_credentials_load_without_exposing_secrets_in_repr():
    credentials = load_credentials()
    assert credentials.region == "eu-central-1"
    assert credentials.session_token == "test-session"
    assert "test-access-key" not in repr(credentials)
    assert "test-secret-key" not in repr(credentials)
    assert "test-session" not in repr(credentials)


def test_missing_credentials_produce_safe_configuration_error(monkeypatch, tmp_path):
    monkeypatch.setenv("AWS_CREDENTIALS_FILE", str(tmp_path / "missing.json"))
    with pytest.raises(ConfigurationError, match="cannot read"):
        load_credentials()


def test_invalid_json_does_not_echo_credential_file(fake_aws_file):
    fake_aws_file.write_text("secret-file-contents", encoding="utf-8")
    with pytest.raises(ConfigurationError) as error:
        load_credentials()
    assert "secret-file-contents" not in str(error.value)
