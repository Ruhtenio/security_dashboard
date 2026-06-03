from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import create_tables
from app.redis_client import get_redis, close_redis
from app.services.ip_manager import sync_redis_blocklist

# Middlewares del pipeline de seguridad (orden importa: se aplican de abajo hacia arriba)
from app.middleware.ip_filter import IPFilterMiddleware
from app.middleware.rate_limiter import RateLimiterMiddleware
from app.middleware.waf import WAFMiddleware

# Routers del Admin API
from app.routers import attacks, blocked_ips, stats, rate_limits, websocket

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Ciclo de vida de la aplicación: startup y shutdown."""
    # ── Startup ──────────────────────────────────────────────────────────────
    logger.info("🚀 Iniciando Security Dashboard...")
    create_tables()
    logger.info("✅ Tablas de base de datos verificadas/creadas.")

    await get_redis()
    logger.info("✅ Conexión Redis establecida.")

    await sync_redis_blocklist()
    logger.info("✅ Lista de bloqueo sincronizada desde DB a Redis.")

    yield

    # ── Shutdown ─────────────────────────────────────────────────────────────
    await close_redis()
    logger.info("🛑 Security Dashboard detenido.")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Sistema de gestión de ciberseguridad con WAF, Rate Limiting y Firewall de IPs.",
    lifespan=lifespan,
)

# ─── CORS ─────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Pipeline de Seguridad (Patrón Interceptor) ───────────────────────────────
# IMPORTANTE: Starlette aplica los middlewares en orden INVERSO al que se agregan.
# El orden real de ejecución será: IPFilter → RateLimiter → WAF
app.add_middleware(WAFMiddleware)           # 3ª capa (se agrega primero → ejecuta última)
app.add_middleware(RateLimiterMiddleware)   # 2ª capa
app.add_middleware(IPFilterMiddleware)     # 1ª capa (se agrega última → ejecuta primera)

# ─── Rutas del Admin API ──────────────────────────────────────────────────────
app.include_router(attacks.router)
app.include_router(blocked_ips.router)
app.include_router(stats.router)
app.include_router(rate_limits.router)
app.include_router(websocket.router)


# ─── Endpoint de salud ────────────────────────────────────────────────────────
@app.get("/health", tags=["Sistema"])
async def health_check():
    """Endpoint de health check para load balancers y monitoreo."""
    try:
        redis = await get_redis()
        await redis.ping()
        redis_status = "ok"
    except Exception:
        redis_status = "error"

    return {
        "status": "ok",
        "version": settings.APP_VERSION,
        "redis": redis_status,
    }


# ─── Endpoint de prueba (para tests del pipeline) ────────────────────────────
@app.get("/probe", tags=["Sistema"])
async def probe():
    """Endpoint de prueba para verificar el pipeline de seguridad."""
    return {"detail": "Petición procesada correctamente por el pipeline de seguridad."}
