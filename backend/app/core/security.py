"""Supabase Auth JWT/JWKS cryptographic verification (Section 6.2).

FastAPI verifies Supabase-issued access tokens against the project's JWKS endpoint,
validates algorithm, issuer, audience, expiry, and subject UUID, and fails closed.
Application roles (CUSTOMER/STAFF/ADMIN) are NEVER taken from token metadata.
"""

import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Annotated, Any, cast
from uuid import UUID

import httpx
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from joserfc import jwt
from joserfc.errors import JoseError
from joserfc.jwk import KeySet, KeySetSerialization
from joserfc.jwt import JWTClaimsRegistry

from app.core.config import Settings
from app.core.errors import ServiceUnavailableError, UnauthorizedError

logger = logging.getLogger(__name__)

# Asymmetric algorithms only; never allow 'none' or symmetric fallback via JWKS.
ALLOWED_JWT_ALGORITHMS = ("ES256", "RS256", "EdDSA")

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True, slots=True)
class VerifiedIdentity:
    """Server-verified identity extracted from a valid Supabase access token."""

    user_id: UUID
    email: str | None
    email_verified: bool
    aal: str | None
    session_id: str | None


class SupabaseJWTVerifier:
    """Caches Supabase JWKS safely, refreshes on key rotation, and fails closed."""

    def __init__(self, settings: Settings, http_client: httpx.AsyncClient | None = None) -> None:
        self._jwks_url = settings.supabase_jwks_url
        self._issuer = settings.supabase_jwt_issuer
        self._audience = settings.supabase_jwt_audience
        self._cache_ttl = settings.jwks_cache_ttl_seconds
        self._min_refresh_interval = settings.jwks_min_refresh_interval_seconds
        self._external_client = http_client

        self._lock = asyncio.Lock()
        self._key_set: KeySet | None = None
        self._last_fetched_at: float = 0.0

    @property
    def is_configured(self) -> bool:
        return bool(self._jwks_url and self._issuer)

    async def _fetch_jwks(self) -> KeySet:
        if not self._jwks_url:
            raise ServiceUnavailableError("Authentication verification is not configured.")

        try:
            if self._external_client is not None:
                response = await self._external_client.get(self._jwks_url, timeout=5.0)
            else:
                async with httpx.AsyncClient(timeout=5.0, follow_redirects=False) as client:
                    response = await client.get(self._jwks_url)
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict) or not payload.get("keys"):
                raise ValueError("Invalid JWKS document.")
            return KeySet.import_key_set(cast(KeySetSerialization, payload))
        except Exception as exc:
            logger.warning("Failed to fetch Supabase JWKS")
            raise UnauthorizedError("Unable to verify authentication token.") from exc

    async def _get_key_set(self, *, force_refresh: bool = False) -> KeySet:
        now = time.monotonic()
        is_fresh = self._key_set is not None and (now - self._last_fetched_at) < self._cache_ttl
        if is_fresh and not force_refresh:
            assert self._key_set is not None
            return self._key_set

        async with self._lock:
            now = time.monotonic()
            if self._key_set is not None:
                age = now - self._last_fetched_at
                if not force_refresh and age < self._cache_ttl:
                    return self._key_set
                if force_refresh and age < self._min_refresh_interval:
                    return self._key_set
            key_set = await self._fetch_jwks()
            self._key_set = key_set
            self._last_fetched_at = time.monotonic()
            return key_set

    def _decode_with_key_set(self, token: str, key_set: KeySet) -> dict[str, Any]:
        assert self._issuer is not None
        decoded = jwt.decode(token, key_set, algorithms=list(ALLOWED_JWT_ALGORITHMS))
        registry = JWTClaimsRegistry(
            iss={"essential": True, "value": self._issuer},
            aud={"essential": True, "value": self._audience},
            exp={"essential": True},
            sub={"essential": True},
        )
        registry.validate(decoded.claims)
        return dict(decoded.claims)

    async def verify_access_token(self, token: str) -> VerifiedIdentity:
        if not self.is_configured:
            raise ServiceUnavailableError("Authentication verification is not configured.")
        if not token or token.count(".") != 2:
            raise UnauthorizedError("Invalid authentication token.")

        key_set = await self._get_key_set(force_refresh=False)
        claims: dict[str, Any]
        try:
            claims = self._decode_with_key_set(token, key_set)
        except JoseError:
            # Retry once with a throttled JWKS refresh to handle key rotation / unknown kid.
            refreshed = await self._get_key_set(force_refresh=True)
            if refreshed is key_set:
                raise UnauthorizedError("Invalid or expired authentication token.") from None
            try:
                claims = self._decode_with_key_set(token, refreshed)
            except JoseError:
                raise UnauthorizedError("Invalid or expired authentication token.") from None

        try:
            user_id = UUID(str(claims["sub"]))
        except (ValueError, KeyError, TypeError):
            raise UnauthorizedError("Invalid authentication subject.") from None

        email = claims.get("email")
        aal = claims.get("aal")
        session_id = claims.get("session_id")
        return VerifiedIdentity(
            user_id=user_id,
            email=str(email) if isinstance(email, str) and email else None,
            email_verified=bool(claims.get("email_confirmed_at") or claims.get("email_verified")),
            aal=str(aal) if isinstance(aal, str) else None,
            session_id=str(session_id) if isinstance(session_id, str) else None,
        )


def get_jwt_verifier(request: Request) -> SupabaseJWTVerifier:
    verifier: SupabaseJWTVerifier = request.app.state.jwt_verifier
    return verifier


async def get_verified_identity(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    verifier: Annotated[SupabaseJWTVerifier, Depends(get_jwt_verifier)],
) -> VerifiedIdentity:
    """FastAPI dependency requiring a valid Supabase Bearer access token."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Authentication required.")
    return await verifier.verify_access_token(credentials.credentials)
