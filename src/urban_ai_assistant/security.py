"""Security utilities: input validation, rate limiting, and HTTP security headers."""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from typing import Deque, Dict, Mapping

from .aqi import POLLUTANT_BREAKPOINTS

MAX_REQUEST_BODY_BYTES = 16_384
MAX_CONCENTRATION_VALUE = 10_000.0
ALLOWED_PROFILES = frozenset({"general", "sensitive", "commuter", "planner"})


class RateLimiter:
    """Thread-safe sliding-window rate limiter with bounded key storage."""

    def __init__(self, max_requests: int = 60, window_seconds: float = 60.0) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, client_key: str) -> bool:
        """Return True if the client is within the allowed request rate."""
        now = time.monotonic()
        cutoff = now - self.window_seconds

        with self._lock:
            if len(self._hits) > 1024:
                stale_keys = [k for k, q in self._hits.items() if not q or q[-1] < cutoff]
                for k in stale_keys:
                    del self._hits[k]

            queue = self._hits.setdefault(client_key, deque())
            while queue and queue[0] < cutoff:
                queue.popleft()

            if len(queue) >= self.max_requests:
                return False

            queue.append(now)
            return True


def validate_readings_payload(raw_readings: object) -> Dict[str, float]:
    """Validate and sanitize a JSON readings dictionary.

    Raises:
        ValueError: If the payload is malformed or contains out-of-range values.
    """
    if not isinstance(raw_readings, Mapping) or not raw_readings:
        raise ValueError("'readings' must be a non-empty object mapping pollutant names to numbers.")

    sanitized: Dict[str, float] = {}
    for key, val in raw_readings.items():
        if not isinstance(key, str):
            raise ValueError("Pollutant keys must be strings.")
        norm_key = key.strip().lower()
        if norm_key not in POLLUTANT_BREAKPOINTS:
            raise ValueError(f"Unsupported pollutant: {key!r}")
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise ValueError(f"Reading for {norm_key!r} must be a number.")
        num = float(val)
        if not math.isfinite(num) or num < 0 or num > MAX_CONCENTRATION_VALUE:
            raise ValueError(
                f"Reading for {norm_key!r} must be between 0 and {MAX_CONCENTRATION_VALUE}."
            )
        sanitized[norm_key] = num

    return sanitized


def validate_profile(profile: object) -> str:
    """Validate audience profile string, defaulting safely."""
    if profile is None:
        return "general"
    if not isinstance(profile, str):
        raise ValueError("Profile must be a string.")
    norm = profile.strip().lower()
    if norm not in ALLOWED_PROFILES:
        raise ValueError(f"Unsupported profile: {profile!r}")
    return norm


def validate_json_content_type(content_type: object) -> None:
    """Ensure POST requests declare an application/json Content-Type."""
    if not isinstance(content_type, str):
        raise ValueError("Content-Type header must be application/json.")
    media_type = content_type.split(";", 1)[0].strip().lower()
    if media_type != "application/json":
        raise ValueError("Content-Type must be application/json.")


def security_headers(is_api: bool = True) -> Dict[str, str]:
    """Return hardened HTTP response headers."""
    headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "X-Permitted-Cross-Domain-Policies": "none",
        "Cross-Origin-Opener-Policy": "same-origin",
        "Cross-Origin-Resource-Policy": "same-origin",
        "Referrer-Policy": "no-referrer",
        "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
        "Content-Security-Policy": (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self'; "
            "img-src 'self' data:; "
            "connect-src 'self'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'"
        ),
    }
    if is_api:
        headers["Cache-Control"] = "no-store"
    return headers
