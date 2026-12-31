import json
import logging

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.logging import JsonFormatter


@pytest.mark.parametrize("options", [
    {"database_url": "sqlite:///test.db"},
    {"database_url": "postgresql+psycopg://missing-db"},
    {"cors_origins": ["*"]},
    {"cors_origins": ["https://*.example.test"]},
    {"cors_origins": ["https://example.test/a"]},
    {"supabase_url": "http://example.test"},
    {"supabase_url": "https://bad:password@example.test"},
    {"environment": "production"},
    {"environment": "production", "cors_origins": ["https://app.example.test"]},
    {"supabase_jwt_algorithms": []},
    {"supabase_jwt_algorithms": ["HS256"]},
    {"supabase_jwt_algorithms": ["none"]},
    {"supabase_jwt_algorithms": ["ES256", "ES256"]},
])
def test_rejects_invalid_settings(options):
    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None, **options)
    assert "password@" not in str(error.value)


def test_secret_redaction_and_normalization():
    settings = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://user:private-value@localhost/test",
        cors_origins=["https://app.example.test/"],
        supabase_url="https://project.example.test/",
        environment="production",
    )
    assert "private-value" not in repr(settings)
    assert settings.supabase_url == "https://project.example.test"
    assert settings.cors_origins == ["https://app.example.test"]


def test_structured_logging_escapes_values():
    message = 'A "quoted" message\ncontinued'
    record = logging.LogRecord("app", logging.WARNING, "", 0, message, (), None)
    data = json.loads(JsonFormatter().format(record))
    assert data["level"] == "WARNING"
    assert data["message"] == message
