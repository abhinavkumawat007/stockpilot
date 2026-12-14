from uuid import uuid4

import jwt
import pytest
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
