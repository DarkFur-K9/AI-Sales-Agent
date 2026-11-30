"""Security utilities: Webhook verification, Admin API authentication, and Rate limiting.

Follows Specification §5, §8 Phase 12, and Edge Cases §14.
"""

import collections
import hashlib
import hmac
import logging
import time
from typing import Dict, Optional, Tuple
from fastapi import Header, HTTPException, Request, Security, status
from fastapi.security import APIKeyHeader

from app.config import get_settings

logger = logging.getLogger("casagrand.security")

API_KEY_NAME = "X-Admin-API-Key"
api_key_header = APIKeyHeader(name=API_KEY_NAME, auto_error=False)


def verify_webhook_signature(
    payload_bytes: bytes,
    signature_header: Optional[str],
    app_secret: Optional[str],
) -> bool:
    """Validate Meta X-Hub-Signature-256 header using constant-time comparison."""
    if not app_secret:
        logger.warning("META_APP_SECRET is not configured; skipping signature validation in dev mode.")
        return True

    if not signature_header:
        logger.warning("Missing X-Hub-Signature-256 header on webhook POST.")
        return False

    if not signature_header.startswith("sha256="):
        logger.warning(f"Invalid signature header format: {signature_header}")
        return False

    expected_signature = signature_header.split("sha256=")[1].strip()

    mac = hmac.new(
        key=app_secret.encode("utf-8"),
        msg=payload_bytes,
        digestmod=hashlib.sha256,
    )
    computed_signature = mac.hexdigest()

    return hmac.compare_digest(computed_signature, expected_signature)


async def verify_admin_api_key(
    api_key: Optional[str] = Security(api_key_header),
) -> str:
    """FastAPI dependency to protect /admin/* endpoints with constant-time comparison."""
    settings = get_settings()
    configured_key = settings.ADMIN_API_KEY

    # If no key configured in environment, require a default or reject
    if not configured_key:
        # Default fallback key for test/dev environment if not explicitly set
        configured_key = "casagrand_admin_secret_key_2026"

    if not api_key:
        logger.warning("Unauthorized admin access attempt: missing X-Admin-API-Key header")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin API key required in 'X-Admin-API-Key' header",
        )

    if not hmac.compare_digest(api_key.encode("utf-8"), configured_key.encode("utf-8")):
        logger.warning("Unauthorized admin access attempt: invalid X-Admin-API-Key")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid Admin API key",
        )

    return api_key


class InMemoryRateLimiter:
    """Sliding-window rate limiter for IP and customer keys.
    
    Prevents webhook flooding (Edge Case 14.8) and brute-force attacks.
    """

    def __init__(self, requests_per_minute: int = 60):
        self.requests_per_minute = requests_per_minute
        # map key -> deque of timestamps
        self._history: Dict[str, collections.deque] = collections.defaultdict(collections.deque)

    def is_allowed(self, key: str, max_requests: Optional[int] = None) -> Tuple[bool, int]:
        """Check if request for key is allowed under sliding 60-second window."""
        limit = max_requests or self.requests_per_minute
        now = time.time()
        window_start = now - 60.0

        q = self._history[key]
        # Remove timestamps older than 60s
        while q and q[0] < window_start:
            q.popleft()

        if len(q) >= limit:
            remaining = 0
            return False, remaining

        q.append(now)
        remaining = max(0, limit - len(q))
        return True, remaining

    def reset(self, key: Optional[str] = None):
        """Reset rate limit history for key or all."""
        if key:
            self._history.pop(key, None)
        else:
            self._history.clear()


# Global in-memory rate limiter instance (60 req/min default per client/IP)
global_rate_limiter = InMemoryRateLimiter(requests_per_minute=60)
