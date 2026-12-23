"""Unit tests for Supabase JWT/JWKS cryptographic verification."""

import time
from uuid import uuid4

import httpx
import pytest
import respx
from joserfc import jwt
from joserfc.jwk import ECKey, KeySet

from app.core.config import Settings
from app.core.errors import ServiceUnavailableError, UnauthorizedError
from app.core.security import SupabaseJWTVerifier

ISSUER = "https://example-project.supabase.co/auth/v1"
JWKS_URL = f"{ISSUER}/.well-known/jwks.json"
AUDIENCE = "authenticated"


def _make_key(kid: str) -> ECKey:
    return ECKey.generate_key("P-256", parameters={"kid": kid, "use": "sig", "alg": "ES256"})


def _make_token(
    key: ECKey,
    *,
    sub: str | None = None,
    iss: str = ISSUER,
    aud: str = AUDIENCE,
    exp_offset: int = 300,
    email: str = "customer@example.com",
    extra: dict[str, object] | None = None,
) -> str:
    claims: dict[str, object] = {
        "sub": sub or str(uuid4()),
        "iss": iss,
        "aud": aud,
        "exp": int(time.time()) + exp_offset,
        "email": email,
        "email_verified": True,
        "aal": "aal1",
    }
    if extra:
        claims.update(extra)
    return jwt.encode({"alg": "ES256", "kid": key.kid}, claims, key)


def _settings() -> Settings:
    return Settings(
        supabase_url="https://example-project.supabase.co",
        jwks_min_refresh_interval_seconds=1,
    )


async def test_valid_token_returns_verified_identity_without_trusting_role_metadata() -> None:
    key = _make_key("kid-1")
    user_id = str(uuid4())
    token = _make_token(key, sub=user_id, extra={"user_metadata": {"role": "ADMIN"}})
    jwks = KeySet([key]).as_dict(private=False)

    with respx.mock:
        respx.get(JWKS_URL).mock(return_value=httpx.Response(200, json=jwks))
        verifier = SupabaseJWTVerifier(_settings())
        identity = await verifier.verify_access_token(token)

    assert str(identity.user_id) == user_id
    assert identity.email == "customer@example.com"
    assert identity.email_verified is True
    assert not hasattr(identity, "role")


async def test_rejects_expired_token() -> None:
    key = _make_key("kid-1")
    token = _make_token(key, exp_offset=-60)
    jwks = KeySet([key]).as_dict(private=False)

    with respx.mock:
        respx.get(JWKS_URL).mock(return_value=httpx.Response(200, json=jwks))
        verifier = SupabaseJWTVerifier(_settings())
        with pytest.raises(UnauthorizedError):
            await verifier.verify_access_token(token)


async def test_rejects_wrong_issuer_and_audience() -> None:
    key = _make_key("kid-1")
    jwks = KeySet([key]).as_dict(private=False)
    bad_iss = _make_token(key, iss="https://evil.example/auth/v1")
    bad_aud = _make_token(key, aud="other-app")

    with respx.mock:
        respx.get(JWKS_URL).mock(return_value=httpx.Response(200, json=jwks))
        verifier = SupabaseJWTVerifier(_settings())
        with pytest.raises(UnauthorizedError):
            await verifier.verify_access_token(bad_iss)
        with pytest.raises(UnauthorizedError):
            await verifier.verify_access_token(bad_aud)


async def test_rejects_tampered_or_wrong_key_token() -> None:
    key_trusted = _make_key("kid-1")
    key_attacker = _make_key("kid-1")
    forged = _make_token(key_attacker)
    jwks = KeySet([key_trusted]).as_dict(private=False)

    with respx.mock:
        respx.get(JWKS_URL).mock(return_value=httpx.Response(200, json=jwks))
        verifier = SupabaseJWTVerifier(_settings())
        with pytest.raises(UnauthorizedError):
            await verifier.verify_access_token(forged)


async def test_rejects_non_uuid_subject() -> None:
    key = _make_key("kid-1")
    token = _make_token(key, sub="not-a-uuid")
    jwks = KeySet([key]).as_dict(private=False)

    with respx.mock:
        respx.get(JWKS_URL).mock(return_value=httpx.Response(200, json=jwks))
        verifier = SupabaseJWTVerifier(_settings())
        with pytest.raises(UnauthorizedError):
            await verifier.verify_access_token(token)


async def test_fails_closed_when_jwks_unavailable() -> None:
    key = _make_key("kid-1")
    token = _make_token(key)

    with respx.mock:
        respx.get(JWKS_URL).mock(return_value=httpx.Response(503))
        verifier = SupabaseJWTVerifier(_settings())
        with pytest.raises(UnauthorizedError):
            await verifier.verify_access_token(token)


async def test_unconfigured_verifier_raises_service_unavailable() -> None:
    verifier = SupabaseJWTVerifier(Settings(supabase_url=None))
    with pytest.raises(ServiceUnavailableError):
        await verifier.verify_access_token("a.b.c")
