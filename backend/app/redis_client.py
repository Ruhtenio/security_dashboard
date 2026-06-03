import redis.asyncio as aioredis
from app.config import settings

_redis_client = None


async def get_redis() -> aioredis.Redis:
    """Return a singleton async Redis client."""
    global _redis_client
    if _redis_client is None:
        _redis_client = aioredis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            db=settings.REDIS_DB,
            password=settings.REDIS_PASSWORD,
            decode_responses=True,
        )
    return _redis_client


async def close_redis():
    global _redis_client
    if _redis_client:
        await _redis_client.aclose()
        _redis_client = None


# ─── Blocked IPs helpers ───────────────────────────────────────────────────────

BLOCKED_IPS_KEY = "security:blocked_ips"
RATE_CONFIG_KEY = "security:rate_config"
EVENTS_CHANNEL = "security:events"


async def is_ip_blocked(redis: aioredis.Redis, ip: str) -> bool:
    return await redis.sismember(BLOCKED_IPS_KEY, ip)


async def block_ip(redis: aioredis.Redis, ip: str):
    await redis.sadd(BLOCKED_IPS_KEY, ip)


async def unblock_ip(redis: aioredis.Redis, ip: str):
    await redis.srem(BLOCKED_IPS_KEY, ip)


async def get_all_blocked_ips(redis: aioredis.Redis) -> set:
    return await redis.smembers(BLOCKED_IPS_KEY)


# ─── Rate limit config helpers ────────────────────────────────────────────────

async def get_rate_config(redis: aioredis.Redis) -> dict:
    config = await redis.hgetall(RATE_CONFIG_KEY)
    if not config:
        return {
            "requests": settings.RATE_LIMIT_REQUESTS,
            "window_seconds": settings.RATE_LIMIT_WINDOW_SECONDS,
        }
    return {
        "requests": int(config.get("requests", settings.RATE_LIMIT_REQUESTS)),
        "window_seconds": int(config.get("window_seconds", settings.RATE_LIMIT_WINDOW_SECONDS)),
    }


async def set_rate_config(redis: aioredis.Redis, requests: int, window_seconds: int):
    await redis.hset(RATE_CONFIG_KEY, mapping={
        "requests": requests,
        "window_seconds": window_seconds,
    })


# ─── Pub/Sub helpers ──────────────────────────────────────────────────────────

async def publish_event(redis: aioredis.Redis, event_json: str):
    await redis.publish(EVENTS_CHANNEL, event_json)
