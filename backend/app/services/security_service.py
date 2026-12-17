"""Security controls: sliding-window AI rate limiting and SSRF URL validation."""

import ipaddress
import socket
import threading
import time
from collections import defaultdict, deque
from urllib.parse import urlparse

from fastapi import Depends, HTTPException, status

from app.api.dependencies import get_current_user
from app.config import Settings, get_settings
from app.models.user import User


class SlidingWindowRateLimiter:
    """Thread-safe in-memory per-user sliding-window rate limiter."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check_and_record(
        self, key: str, max_requests: int, window_seconds: int = 60
    ) -> tuple[bool, int]:
        """Record a request if under quota; return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - window_seconds

        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= max_requests:
                retry_after = max(1, int(bucket[0] + window_seconds - now) + 1)
                return False, retry_after

            bucket.append(now)
            return True, 0

    def reset(self) -> None:
        """Clear all recorded rate-limit windows (useful in tests)."""
        with self._lock:
            self._buckets.clear()


ai_rate_limiter = SlidingWindowRateLimiter()


def enforce_ai_rate_limit(
    current_user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> None:
    """FastAPI dependency enforcing per-user AI endpoint rate limits."""
    key = f"user:{current_user.id}"
    allowed, retry_after = ai_rate_limiter.check_and_record(
        key=key,
        max_requests=settings.ai_rate_limit_per_minute,
        window_seconds=60,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Rate limit exceeded ({settings.ai_rate_limit_per_minute} AI requests/min). "
                f"Retry after {retry_after}s."
            ),
            headers={"Retry-After": str(retry_after)},
        )


def _is_disallowed_ip(ip_str: str) -> bool:
    """Return True if an IP address is private, loopback, link-local, or reserved."""
    ip_obj = ipaddress.ip_address(ip_str)
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def validate_safe_external_url(raw_url: str, resolve_dns: bool = True) -> str:
    """Validate an external HTTP/HTTPS URL and block SSRF targets."""
    cleaned = (raw_url or "").strip()
    parsed = urlparse(cleaned)

    if parsed.scheme not in ("http", "https"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only http and https URLs are permitted.",
        )

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname or hostname in {"localhost", "localhost.localdomain"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Internal or localhost URLs are blocked for security.",
        )

    # Check literal IP hostnames directly
    try:
        if _is_disallowed_ip(hostname):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Private, loopback, or metadata IP addresses are blocked.",
            )
        return cleaned
    except ValueError:
        pass

    if resolve_dns:
        try:
            addr_info = socket.getaddrinfo(hostname, None)
        except socket.gaierror as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unable to resolve external hostname.",
            ) from exc

        for entry in addr_info:
            resolved_ip = entry[4][0]
            if _is_disallowed_ip(resolved_ip):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Target hostname resolves to a restricted internal IP address.",
                )

    return cleaned
