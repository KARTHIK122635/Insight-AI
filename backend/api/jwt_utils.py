import os
import secrets
import datetime
import logging
from typing import Dict, Any, Optional
import jwt

logger = logging.getLogger("insight_ai.jwt")

JWT_ALGORITHM = "HS256"
JWT_EXPIRY_DAYS = 7

WEAK_KNOWN_SECRETS = {
    "insight_ai_deterministic_secret_key_2026_enterprise",
    "secret",
    "changeme",
    "default",
    "replace_with_a_long_random_secret_key",
}


def resolve_jwt_secret() -> str:
    """
    Resolve JWT signing secret securely.
    - Fails fast with RuntimeError if JWT_SECRET is explicitly set to a weak value (< 32 chars or known placeholder).
    - Fails fast with RuntimeError if running in production (RENDER / INSIGHT_ENV=production) without JWT_SECRET.
    - Generates an ephemeral cryptographically random 256-bit secret only for local dev / pytest when unset.
    """
    env_secret = os.getenv("JWT_SECRET", "").strip()
    is_prod = bool(os.getenv("RENDER")) or os.getenv("INSIGHT_ENV", "").lower() == "production"

    if env_secret:
        if len(env_secret) < 32 or env_secret.lower() in WEAK_KNOWN_SECRETS:
            raise RuntimeError(
                "CRITICAL SECURITY ERROR: JWT_SECRET is missing or weak. "
                "Provide a unique random secret of at least 32 characters."
            )
        return env_secret

    if is_prod:
        raise RuntimeError(
            "CRITICAL SECURITY ERROR: JWT_SECRET environment variable must be configured in production."
        )

    logger.warning("JWT_SECRET not set in local/test environment; using ephemeral random process secret.")
    return secrets.token_hex(32)


JWT_SECRET = resolve_jwt_secret()


def create_session_jwt(user_data: Dict[str, Any]) -> str:
    """Generate signed HS256 JWT session token with 7-day expiration."""
    now = datetime.datetime.now(datetime.timezone.utc)
    payload = {
        "sub": str(user_data.get("google_id") or user_data.get("email")),
        "email": user_data.get("email"),
        "name": user_data.get("name"),
        "picture": user_data.get("picture"),
        "role": user_data.get("role", "Data Analyst"),
        "provider": user_data.get("provider", "insight_ai"),
        "iat": int(now.timestamp()),
        "exp": int((now + datetime.timedelta(days=JWT_EXPIRY_DAYS)).timestamp()),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_session_jwt(token: str) -> Optional[Dict[str, Any]]:
    """Decode and validate session JWT."""
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except Exception as err:
        logger.warning(f"JWT decode failure: {err}")
        return None
