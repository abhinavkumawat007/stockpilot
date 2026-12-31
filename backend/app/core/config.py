from functools import lru_cache
from typing import Literal

from pydantic import Field, HttpUrl, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", env_ignore_empty=True, hide_input_in_errors=True
    )

    environment: Literal["development", "test", "production"] = "development"
    database_url: SecretStr
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )
    supabase_url: str | None = None
    supabase_jwt_audience: str = Field(default="authenticated", min_length=1)
    supabase_jwt_algorithms: list[Literal["ES256", "RS256"]] = Field(default_factory=lambda: ["ES256"])
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @field_validator("supabase_jwt_algorithms")
    @classmethod
    def validate_jwt_algorithms(cls, algorithms: list[Literal["ES256", "RS256"]]) -> list[Literal["ES256", "RS256"]]:
        if not algorithms:
            raise ValueError("Configure at least one supported JWT signing algorithm")
        if len(set(algorithms)) != len(algorithms):
            raise ValueError("Duplicate JWT signing algorithms are not allowed")
        return algorithms

    @field_validator("database_url")
    @classmethod
    def validate_database(cls, value: SecretStr) -> SecretStr:
        try:
            url = make_url(value.get_secret_value())
        except (ArgumentError, ValueError):
            raise ValueError("Invalid DATABASE_URL") from None
        if url.drivername != "postgresql+psycopg" or not url.host or not url.database:
            raise ValueError("Use postgresql+psycopg with a host and database")
        return value

    @field_validator("cors_origins")
    @classmethod
    def validate_origins(cls, origins: list[str]) -> list[str]:
        return [validate_origin(origin) for origin in origins]

    @field_validator("supabase_url")
    @classmethod
    def validate_project(cls, value: str | None) -> str | None:
        if value is None:
            return None
        origin = validate_origin(value)
        if not origin.startswith("https://"):
            raise ValueError("SUPABASE_URL must be HTTPS")
        return origin

    @model_validator(mode="after")
    def check_production(self):
        if self.environment == "production":
            if any(not origin.startswith("https://") for origin in self.cors_origins):
                raise ValueError("Production CORS requires explicit HTTPS origins")
            password = make_url(self.database_url.get_secret_value()).password
            if not password or password == "stockpilot_dev":
                raise ValueError("Set dedicated production database credentials")
        return self


def validate_origin(value: str) -> str:
    url = HttpUrl(value)
    if (
        not url.host or "*" in value or url.username or url.password
        or url.query or url.fragment or url.path != "/" or str(url) != value.rstrip("/") + "/"
    ):
        raise ValueError("Expected an explicit HTTP(S) origin without credentials or a path")
    return str(url).rstrip("/")


@lru_cache
def get_settings() -> Settings:
    return Settings()
