from functools import lru_cache
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import get_settings

bearer = HTTPBearer(auto_error=False)


@lru_cache(maxsize=4)
def signing_keys(issuer: str) -> jwt.PyJWKClient:
    # Only the configured issuer determines the signing key URL.
    return jwt.PyJWKClient(f"{issuer}/.well-known/jwks.json", timeout=4, lifespan=300)


def unauthorized() -> HTTPException:
    return HTTPException(401, "Valid access token required.", headers={"WWW-Authenticate": "Bearer"})


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> UUID:
    return verify_subject(credentials, ("ES256", "RS256"))


def get_es256_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> UUID:
    return verify_subject(credentials, ("ES256",))


def verify_subject(credentials: HTTPAuthorizationCredentials | None, allowed_algorithms: tuple[str, ...]) -> UUID:
    """Verify Supabase identity. Workspace membership must be checked separately."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized()

    settings = get_settings()
    if not settings.supabase_url:
        raise HTTPException(503, "Identity verification is unavailable.")

    token = credentials.credentials
    issuer = f"{settings.supabase_url}/auth/v1"
    try:
        header = jwt.get_unverified_header(token)
        if header.get("alg") not in allowed_algorithms or not isinstance(header.get("kid"), str):
            raise unauthorized()
        key = signing_keys(issuer).get_signing_key_from_jwt(token)
        if key.algorithm_name != header["alg"]:
            raise unauthorized()
        claims = jwt.decode(
            token,
            key.key,
            algorithms=[key.algorithm_name],
            issuer=issuer,
            audience=settings.supabase_jwt_audience,
            options={"require": ["exp", "iss", "aud", "sub"]},
        )
        if not isinstance(claims["sub"], str):
            raise unauthorized()
        return UUID(claims["sub"])
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(503, "Identity verification is unavailable.") from None
    except (jwt.PyJWTError, ValueError, TypeError, OverflowError):
        raise unauthorized() from None
