"""Tests del middleware IPFilterMiddleware."""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from starlette.testclient import TestClient
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from app.middleware.ip_filter import IPFilterMiddleware


def homepage(request):
    return JSONResponse({"status": "ok"})


def build_app(blocked_ips: set = None):
    """Construye una app Starlette mínima para testing."""
    app = Starlette(routes=[Route("/", homepage), Route("/probe", homepage)])
    app.add_middleware(IPFilterMiddleware)
    return app


@pytest.mark.asyncio
async def test_blocked_ip_returns_403():
    """Una IP en la lista negra debe recibir 403."""
    with patch("app.middleware.ip_filter.get_redis") as mock_get_redis, \
         patch("app.middleware.ip_filter.is_ip_blocked", return_value=True):
        mock_get_redis.return_value = AsyncMock()
        app = build_app()
        client = TestClient(app, raise_server_exceptions=False)
        # Simular IP que no es localhost
        response = client.get("/probe", headers={"X-Forwarded-For": "192.168.1.100"})
        assert response.status_code == 403
        data = response.json()
        assert data["type"] == "BLOCKED_IP"


@pytest.mark.asyncio
async def test_clean_ip_passes_through():
    """Una IP no bloqueada debe pasar al siguiente middleware."""
    with patch("app.middleware.ip_filter.get_redis") as mock_get_redis, \
         patch("app.middleware.ip_filter.is_ip_blocked", return_value=False):
        mock_get_redis.return_value = AsyncMock()
        app = build_app()
        client = TestClient(app, raise_server_exceptions=False)
        response = client.get("/probe", headers={"X-Forwarded-For": "203.0.113.1"})
        assert response.status_code == 200


def test_localhost_always_passes():
    """127.0.0.1 está en whitelist y nunca debe bloquearse."""
    with patch("app.middleware.ip_filter.get_redis") as mock_get_redis, \
         patch("app.middleware.ip_filter.is_ip_blocked", return_value=True):
        mock_get_redis.return_value = AsyncMock()
        app = build_app()
        client = TestClient(app, raise_server_exceptions=False)
        # Enviar explícitamente 127.0.0.1 vía X-Forwarded-For (whitelist)
        response = client.get("/probe", headers={"X-Forwarded-For": "127.0.0.1"})
        assert response.status_code == 200
