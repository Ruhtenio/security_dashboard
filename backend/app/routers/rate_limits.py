from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.models import RateLimitConfig
from app.schemas import RateLimitConfigOut, RateLimitConfigUpdate
from app.redis_client import get_redis, set_rate_config, get_rate_config
from app.config import settings

router = APIRouter(prefix="/api/rate-limits", tags=["Rate Limiting"])


@router.get("", response_model=List[RateLimitConfigOut])
def list_rate_configs(db: Session = Depends(get_db)):
    """Lista todas las configuraciones de rate limit."""
    return db.query(RateLimitConfig).all()


@router.get("/active")
async def get_active_config():
    """Obtiene la configuración activa de rate limit desde Redis (fuente de verdad en tiempo real)."""
    redis = await get_redis()
    config = await get_rate_config(redis)
    return config


@router.put("/global")
async def update_global_rate_limit(payload: RateLimitConfigUpdate, db: Session = Depends(get_db)):
    """
    Actualiza la configuración global de rate limiting.
    El cambio toma efecto inmediatamente en Redis.
    """
    # Leer valores actuales de Redis como base
    redis = await get_redis()
    current = await get_rate_config(redis)

    new_requests = payload.requests if payload.requests is not None else current["requests"]
    new_window = payload.window_seconds if payload.window_seconds is not None else current["window_seconds"]

    if new_requests < 1:
        raise HTTPException(status_code=422, detail="requests debe ser >= 1")
    if new_window < 1:
        raise HTTPException(status_code=422, detail="window_seconds debe ser >= 1")

    # Actualizar Redis (efecto inmediato en el middleware)
    await set_rate_config(redis, new_requests, new_window)

    # Persistir / actualizar en SQLite
    db_config = db.query(RateLimitConfig).filter_by(name="global").first()
    if db_config:
        if payload.requests is not None:
            db_config.requests = new_requests
        if payload.window_seconds is not None:
            db_config.window_seconds = new_window
        if payload.is_active is not None:
            db_config.is_active = payload.is_active
    else:
        db_config = RateLimitConfig(
            name="global",
            requests=new_requests,
            window_seconds=new_window,
        )
        db.add(db_config)
    db.commit()

    return {
        "detail": "Configuración de rate limit actualizada",
        "requests": new_requests,
        "window_seconds": new_window,
    }
