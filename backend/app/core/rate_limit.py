import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status


class SlidingWindowRateLimiter:
    """In-process per-client sliding-window rate limiter for auth and AI endpoints."""

    def __init__(self, *, max_requests: int, window_seconds: int, scope: str) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.scope = scope
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def reset(self) -> None:
        self._hits.clear()

    async def __call__(self, request: Request) -> None:
        client_host = request.client.host if request.client else "unknown"
        key = f"{self.scope}:{client_host}"
        now = time.monotonic()
        cutoff = now - self.window_seconds
        bucket = self._hits[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded; please retry shortly.",
            )
        bucket.append(now)


auth_rate_limiter = SlidingWindowRateLimiter(max_requests=30, window_seconds=60, scope="auth")
ai_rate_limiter = SlidingWindowRateLimiter(max_requests=20, window_seconds=60, scope="ai")