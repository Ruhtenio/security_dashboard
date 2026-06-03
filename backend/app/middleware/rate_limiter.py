import time
import logging
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.redis_client import get_redis, get_rate_config

logger = logging.getLogger(__name__)


class RateLimiterMiddleware(BaseHTTPMiddleware):
    """
    Segunda capa del pipeline de seguridad.
    Implementa rate limiting con algoritmo de Ventana Deslizante usando Redis Sorted Sets.

    Funcionamiento:
    - Clave Redis: rl:{ip}
    - Sorted Set donde el score es el timestamp Unix en millisegundos
    - En cada request:
        1. Elimina entradas más antiguas que la ventana de tiempo
        2. Cuenta entradas restantes
        3. Si supera el límite → 429
        4. Si no → agrega la entrada actual y continúa
    """

    # Rutas excluidas del rate limiting
    EXCLUDED_PATHS = {"/health", "/docs", "/openapi.json", "/redoc"}

    async def dispatch(self, request: Request, call_next):
        # Saltar rutas excluidas
        if request.url.path in self.EXCLUDED_PATHS:
            return await call_next(request)

        client_ip = getattr(request.state, "client_ip", request.client.host)
        redis = await get_redis()
        config = await get_rate_config(redis)

        max_requests = config["requests"]
        window_ms = config["window_seconds"] * 1000
        now_ms = int(time.time() * 1000)
        window_start_ms = now_ms - window_ms
        key = f"rl:{client_ip}"

        # Pipeline Redis atómica para eficiencia
        pipe = redis.pipeline()
        pipe.zremrangebyscore(key, 0, window_start_ms)   # Limpiar entradas viejas
        pipe.zcard(key)                                    # Contar requests actuales
        pipe.zadd(key, {str(now_ms): now_ms})             # Agregar request actual
        pipe.expire(key, config["window_seconds"] + 1)    # TTL auto-limpieza
        results = await pipe.execute()

        request_count = results[1]  # resultado de zcard (antes de agregar el actual)

        if request_count >= max_requests:
            retry_after = config["window_seconds"]
            logger.warning(
                f"[RATE_LIMIT] IP {client_ip} superó el límite: "
                f"{request_count}/{max_requests} en {config['window_seconds']}s"
            )
            await self._log_event(request, client_ip, request_count, max_requests)
            return JSONResponse(
                status_code=429,
                headers={"Retry-After": str(retry_after)},
                content={
                    "error": "Too Many Requests",
                    "detail": f"Límite de {max_requests} peticiones por {config['window_seconds']}s superado.",
                    "ip": client_ip,
                    "type": "RATE_LIMIT",
                    "retry_after": retry_after,
                }
            )

        # Agregar headers informativos de rate limit
        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(max_requests)
        response.headers["X-RateLimit-Remaining"] = str(max(0, max_requests - request_count - 1))
        response.headers["X-RateLimit-Window"] = str(config["window_seconds"])
        return response

    async def _log_event(self, request: Request, ip: str, count: int, limit: int):
        try:
            from app.services.attack_logger import log_attack
            await log_attack(
                ip_address=ip,
                attack_type="RATE_LIMIT",
                path=str(request.url.path),
                method=request.method,
                user_agent=request.headers.get("user-agent"),
                payload_snippet=f"Requests en ventana: {count}/{limit}",
                severity="MEDIUM",
            )
        except Exception as e:
            logger.error(f"Error al registrar evento de rate limit: {e}")
