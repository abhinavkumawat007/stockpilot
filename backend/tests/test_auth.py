from time import time
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app.core import auth
from app.core.config import Settings

def credentials(token):
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


def test_auth_verifies_signature_and_returns_subject(signed):
    user = uuid4()
    assert auth.get_current_user(signed(sub=str(user))) == user


@pytest.mark.parametrize("claims", [
    {"wrong_key": True}, {"exp": 1}, {"exp": None}, {"iss": "https://other.example"},
    {"aud": "others"}, {"sub": "invalid-user"}, {"sub": None},
    {"nbf": int(time()) + 3600},
])
def test_bad_tokens_fail_closed(signed, claims):
    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(signed(**claims))
    assert exc.value.status_code == 401


@pytest.mark.parametrize("value", [None, credentials("malformed")])
def test_missing_or_malformed_token(value):
    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(value)
    assert exc.value.status_code == 401
    assert exc.value.headers["WWW-Authenticate"] == "Bearer"


def test_missing_project(monkeypatch):
    monkeypatch.setattr(auth, "get_settings", lambda: Settings(supabase_url=None))
    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(credentials("token"))
    assert exc.value.status_code == 503


def test_key_service_failure(signed, monkeypatch):
    def fail(client):
        raise jwt.PyJWKClientConnectionError("internal connection information")

    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", fail)
    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(signed())
    assert exc.value.status_code == 503
    assert "internal" not in exc.value.detail


def test_algorithms_and_key_ids_are_restricted(signed):
    valid = signed().credentials
    claims = jwt.decode(valid, options={"verify_signature": False})
    tokens = [jwt.encode(claims, key=None, algorithm="none", headers={"kid": "fixture"}),
              jwt.encode(claims, "fixture-only-key" * 3, algorithm="HS256", headers={"kid": "fixture"})]
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    tokens += [jwt.encode(claims, key, algorithm="RS256", headers={"kid": "unknown"}),
               jwt.encode(claims, key, algorithm="RS256"),
               jwt.encode(claims, key, algorithm="RS256", headers={"kid": "fixture"})]
    for token in tokens:
        with pytest.raises(HTTPException) as exc:
            auth.get_current_user(credentials(token))
        assert exc.value.status_code == 401


def test_rsa_signing_key_requires_explicit_configuration(signed, monkeypatch):
    claims = jwt.decode(signed().credentials, options={"verify_signature": False})
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key(), as_dict=True)
    jwk.update(kid="rsa-fixture", alg="RS256", use="sig")
    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", lambda _client: {"keys": [jwk]})
    token = jwt.encode(claims, key, algorithm="RS256", headers={"kid": "rsa-fixture"})

    # Default policy is ES256-only.
    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(credentials(token))
    assert exc.value.status_code == 401

    # Explicit opt-in enables RS256 alongside ES256.
    monkeypatch.setattr(
        auth, "get_settings",
        lambda: Settings(_env_file=None, supabase_url="https://project.example.test", supabase_jwt_algorithms=["ES256", "RS256"]),
    )
    assert str(auth.get_current_user(credentials(token))) == claims["sub"]
