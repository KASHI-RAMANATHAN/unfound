import math
import time
from collections import defaultdict, deque
from threading import Lock
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from app.core.config import get_settings

class InMemoryRateLimiter:
    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests, self.window = max_requests, window_seconds
        self._hits = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str) -> tuple[bool, int, int]:
        """Return (allowed, retry_after_seconds, remaining)."""
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > self.window:
                q.popleft()
            if len(q) >= self.max_requests:
                retry_after = max(1, math.ceil(self.window - (now - q[0]))) if q else max(1, self.window)
                return False, retry_after, 0
            q.append(now)
            return True, 0, max(0, self.max_requests - len(q))

    def allow(self, key: str) -> bool:
        return self.check(key)[0]

_limiter = None
def get_limiter():
    global _limiter
    if _limiter is None:
        s = get_settings()
        _limiter = InMemoryRateLimiter(s.rate_limit_requests, s.rate_limit_window_seconds)
    return _limiter

def reset_limiter() -> None:
    global _limiter
    _limiter = None

class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path.endswith("/health") or request.url.path.endswith("/health/live"):
            return await call_next(request)
        # Locally hosted catalogue photographs are static files, not API traffic.
        if request.url.path.startswith("/static/"):
            return await call_next(request)
        client = request.client.host if request.client else "unknown"
        settings = get_settings()
        allowed, retry_after, remaining = get_limiter().check(client)
        if not allowed:
            response = JSONResponse(
                status_code=429,
                content={
                    "error": {
                        "code": "rate_limited",
                        "message": "Rate limit exceeded. Please retry shortly.",
                        "details": {"retry_after_seconds": retry_after},
                    }
                },
                headers={"Retry-After": str(retry_after)},
            )
            response.headers["X-RateLimit-Limit"] = str(settings.rate_limit_requests)
            response.headers["X-RateLimit-Remaining"] = "0"
            response.headers["X-RateLimit-Reset"] = str(retry_after)
            return response
        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(settings.rate_limit_requests)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
