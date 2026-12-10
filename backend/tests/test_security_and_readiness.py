from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.rate_limit import SlidingWindowRateLimiter
from app.main import app


def test_security_headers_present() -> None:
    client = TestClient(app)
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert res.headers.get("Permissions-Policy") == "camera=(), microphone=(), geolocation=()"


def test_production_settings_reject_insecure_jwt_and_wildcard_cors() -> None:
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings(
            app_env="production",
            jwt_secret_key="dev-only-secret-change-before-production-32chars",
            cors_origins="https://lostlens.example.com",
        )

    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        Settings(
            app_env="production",
            jwt_secret_key="a-very-strong-production-secret-key-at-least-32-chars",
            cors_origins="*",
        )

    valid_prod = Settings(
        app_env="production",
        jwt_secret_key="a-very-strong-production-secret-key-at-least-32-chars",
        cors_origins="https://lostlens.example.com",
    )
    assert valid_prod.app_env == "production"


@pytest.mark.asyncio
async def test_sliding_window_rate_limiter_enforces_limit() -> None:
    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60, scope="test")
    req = SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"))

    await limiter(req)  # type: ignore[arg-type]
    await limiter(req)  # type: ignore[arg-type]
    with pytest.raises(HTTPException) as exc:
        await limiter(req)  # type: ignore[arg-type]
    assert exc.value.status_code == 429
    limiter.reset()
