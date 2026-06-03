"""Tests del middleware RateLimiterMiddleware."""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from starlette.testclient import TestClient
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route


def probe(request):
    return JSONResponse({"status": "ok"})


def build_rate_limiter_app():
    from app.middleware.rate_limiter import RateLimiterMiddleware
    app = Starlette(routes=[Route("/probe", probe), Route("/health", probe)])
    app.add_middleware(RateLimiterMiddleware)
    return app


def make_redis_mock(request_count: int):
    """Crea un mock de Redis con pipeline que simula N requests previos."""
    pipe_mock = MagicMock()
    pipe_mock.zremrangebyscore = MagicMock()
    pipe_mock.zcard = MagicMock()
    pipe_mock.zadd = MagicMock()
    pipe_mock.expire = MagicMock()
    # execute() es async → AsyncMock con resultado [_, zcard_result, _, _]
    pipe_mock.execute = AsyncMock(return_value=[0, request_count, 1, True])

    redis_mock = MagicMock()
    redis_mock.pipeline = MagicMock(return_value=pipe_mock)
    return redis_mock


# get_redis() es una corrutina, así que el patch debe retornar AsyncMock
def make_get_redis(request_count: int):
    redis_mock = make_redis_mock(request_count)
    async def _get_redis():
        return redis_mock
    return _get_redis


def make_get_config(max_requests: int = 5, window_seconds: int = 60):
    config = {"requests": max_requests, "window_seconds": window_seconds}
    async def _get_rate_config(redis):
        return config
    return _get_rate_config


# ─── Tests de Rate Limiting ───────────────────────────────────────────────────

def test_first_request_passes():
    """El primer request siempre debe pasar (0 requests previos)."""
    with patch("app.middleware.rate_limiter.get_redis", make_get_redis(0)), \
         patch("app.middleware.rate_limiter.get_rate_config", make_get_config(5)):
        app = build_rate_limiter_app()
        client = TestClient(app, raise_server_exceptions=False)
        response = client.get("/probe", headers={"X-Forwarded-For": "10.0.0.1"})
        assert response.status_code == 200


def test_within_limit_passes():
    """Requests dentro del límite deben pasar con headers X-RateLimit-*."""
    with patch("app.middleware.rate_limiter.get_redis", make_get_redis(3)), \
         patch("app.middleware.rate_limiter.get_rate_config", make_get_config(5)):
        app = build_rate_limiter_app()
        client = TestClient(app, raise_server_exceptions=False)
        response = client.get("/probe", headers={"X-Forwarded-For": "10.0.0.2"})
        assert response.status_code == 200
        assert "X-RateLimit-Limit" in response.headers
        assert response.headers["X-RateLimit-Limit"] == "5"
        assert "X-RateLimit-Remaining" in response.headers


def test_rate_limit_exceeded_returns_429():
    """Superar el límite debe devolver HTTP 429."""
    with patch("app.middleware.rate_limiter.get_redis", make_get_redis(5)), \
         patch("app.middleware.rate_limiter.get_rate_config", make_get_config(5)), \
         patch("app.middleware.rate_limiter.RateLimiterMiddleware._log_event", new_callable=AsyncMock):
        app = build_rate_limiter_app()
        client = TestClient(app, raise_server_exceptions=False)
        response = client.get("/probe", headers={"X-Forwarded-For": "10.0.0.3"})
        assert response.status_code == 429
        data = response.json()
        assert data["type"] == "RATE_LIMIT"
        assert "retry_after" in data
        assert "Retry-After" in response.headers


def test_rate_limit_response_body():
    """La respuesta 429 debe tener los campos correctos."""
    with patch("app.middleware.rate_limiter.get_redis", make_get_redis(100)), \
         patch("app.middleware.rate_limiter.get_rate_config", make_get_config(10, 30)), \
         patch("app.middleware.rate_limiter.RateLimiterMiddleware._log_event", new_callable=AsyncMock):
        app = build_rate_limiter_app()
        client = TestClient(app, raise_server_exceptions=False)
        response = client.get("/probe", headers={"X-Forwarded-For": "10.0.0.4"})
        assert response.status_code == 429
        data = response.json()
        assert data["error"] == "Too Many Requests"
        assert data["retry_after"] == 30


def test_health_endpoint_excluded_from_rate_limit():
    """/health está excluido del rate limiting (nunca debe dar 429)."""
    # Aunque el mock diga 9999 requests, /health no llega al rate limiter
    with patch("app.middleware.rate_limiter.get_redis", make_get_redis(9999)), \
         patch("app.middleware.rate_limiter.get_rate_config", make_get_config(1)):
        app = build_rate_limiter_app()
        client = TestClient(app, raise_server_exceptions=False)
        response = client.get("/health")
        assert response.status_code == 200


def test_different_ips_have_independent_limits():
    """Cada IP tiene su propio contador independiente."""
    # IP A: dentro del límite (2 requests previos de 5)
    with patch("app.middleware.rate_limiter.get_redis", make_get_redis(2)), \
         patch("app.middleware.rate_limiter.get_rate_config", make_get_config(5)):
        app = build_rate_limiter_app()
        client = TestClient(app, raise_server_exceptions=False)
        resp_a = client.get("/probe", headers={"X-Forwarded-For": "1.1.1.1"})
        assert resp_a.status_code == 200

    # IP B: sobre el límite (5 requests previos de 5)
    with patch("app.middleware.rate_limiter.get_redis", make_get_redis(5)), \
         patch("app.middleware.rate_limiter.get_rate_config", make_get_config(5)), \
         patch("app.middleware.rate_limiter.RateLimiterMiddleware._log_event", new_callable=AsyncMock):
        app = build_rate_limiter_app()
        client = TestClient(app, raise_server_exceptions=False)
        resp_b = client.get("/probe", headers={"X-Forwarded-For": "2.2.2.2"})
        assert resp_b.status_code == 429
