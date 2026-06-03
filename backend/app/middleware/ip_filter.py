import time
import logging
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.redis_client import get_redis, is_ip_blocked, BLOCKED_IPS_KEY

logger = logging.getLogger(__name__)


class IPFilterMiddleware(BaseHTTPMiddleware):
    """
    Primera capa del pipeline de seguridad.
    Bloquea inmediatamente cualquier IP que esté en la lista negra de Redis.
    Las IPs en la lista blanca siempre pasan sin importar el estado.
    """

    # IPs que nunca serán bloqueadas (localhost para desarrollo)
    WHITELIST = {"127.0.0.1", "::1"}

    async def dispatch(self, request: Request, call_next):
        client_ip = self._get_client_ip(request)
        request.state.client_ip = client_ip

        # 1. Comprobar lista blanca - siempre pasa
        if client_ip in self.WHITELIST:
            return await call_next(request)

        # 2. Comprobar lista negra en Redis (O(1))
        redis = await get_redis()
        if await is_ip_blocked(redis, client_ip):
            logger.warning(f"[IP_FILTER] IP bloqueada intentó acceder: {client_ip} → {request.url.path}")
            await self._log_event(request, client_ip)
            return JSONResponse(
                status_code=403,
                content={
                    "error": "Forbidden",
                    "detail": "Tu IP ha sido bloqueada por actividad sospechosa.",
                    "ip": client_ip,
                    "type": "BLOCKED_IP",
                }
            )

        return await call_next(request)

    def _get_client_ip(self, request: Request) -> str:
        """Obtiene la IP real del cliente manejando proxies."""
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip.strip()
        return request.client.host if request.client else "unknown"

    async def _log_event(self, request: Request, ip: str):
        """Publica el evento al sistema de logging centralizado."""
        try:
            from app.services.attack_logger import log_attack
            await log_attack(
                ip_address=ip,
                attack_type="BLOCKED_IP",
                path=str(request.url.path),
                method=request.method,
                user_agent=request.headers.get("user-agent"),
                severity="HIGH",
            )
        except Exception as e:
            logger.error(f"Error al registrar evento de IP bloqueada: {e}")
