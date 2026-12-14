import os
import time
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

from app.core import auth

# Keep unit tests independent of developer settings and external services.
os.environ.update(
    ENVIRONMENT="test",
    DATABASE_URL="postgresql+psycopg://localhost/stockpilot_test",
    CORS_ORIGINS='["http://localhost:3000","http://127.0.0.1:3000"]',
    SUPABASE_URL="https://project.example.test",
    SUPABASE_JWT_AUDIENCE="authenticated",
    LOG_LEVEL="INFO",
)


@pytest.fixture(scope="session")
def postgres():
    dsn = os.getenv("INVENTORY_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set INVENTORY_TEST_DATABASE_URL for isolated PostgreSQL tests")
    url = make_url(dsn)
    if (
        url.drivername != "postgresql+psycopg"
        or url.database != "stockpilot_test"
        or url.host not in {"localhost", "127.0.0.1", "::1"}
        or url.query
    ):
        pytest.fail("Inventory tests require a loopback PostgreSQL stockpilot_test database")
    engine = create_engine(url, connect_args={"connect_timeout": 3}, hide_parameters=True)
    try:
        with engine.connect() as connection:
            tables = set(inspect(connection).get_table_names())
            if tables - {"alembic_version"}:
                pytest.fail("Use an empty or baseline-only disposable test database")
            if tables and connection.execute(text("SELECT version_num FROM alembic_version")).scalars().all() not in (
                [], ["0001_baseline"]
            ):
                pytest.fail("Expected the empty baseline revision")
            assert connection.scalar(text("SELECT 1")) == 1
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def signed(monkeypatch):
    # Each case models a distinct issuer key set, including JWKS outages.
    issuer = "https://project.example.test/auth/v1"
    auth.signing_keys.cache_clear()
    key = ec.generate_private_key(ec.SECP256R1())
    jwk = jwt.algorithms.ECAlgorithm.to_jwk(key.public_key(), as_dict=True)
    jwk.update(kid="fixture", alg="ES256", use="sig")

    def fetch(client):
        assert client.uri == f"{issuer}/.well-known/jwks.json"
        return {"keys": [jwk]}

    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", fetch)

    def make_token(*, wrong_key=False, **changes):
        claims = {
            "sub": str(uuid4()), "aud": "authenticated", "iss": issuer,
            "exp": int(time.time()) + 300,
        }
        claims.update(changes)
        private_key = ec.generate_private_key(ec.SECP256R1()) if wrong_key else key
        return HTTPAuthorizationCredentials(scheme="Bearer", credentials=jwt.encode(
            claims, private_key, algorithm="ES256", headers={"kid": "fixture"}
        ))

    yield make_token
    auth.signing_keys.cache_clear()
