import logging
from typing import Optional
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import BlockedIP
from app.redis_client import get_redis, block_ip, unblock_ip, get_all_blocked_ips

logger = logging.getLogger(__name__)


async def block_ip_service(ip: str, reason: str = "Manual block", blocked_by: str = "admin") -> BlockedIP:
    """
    Bloquea una IP en Redis (efecto inmediato) y persiste en SQLite (forense).
    Si la IP ya existe pero estaba inactiva, la reactiva.
    """
    db: Session = SessionLocal()
    try:
        # Comprobar si ya existe en DB
        existing = db.query(BlockedIP).filter_by(ip_address=ip).first()
        if existing:
            existing.is_active = True
            existing.reason = reason
            existing.blocked_by = blocked_by
            existing.attack_count += 1
            db.commit()
            db.refresh(existing)
            record = existing
        else:
            record = BlockedIP(
                ip_address=ip,
                reason=reason,
                blocked_by=blocked_by,
            )
            db.add(record)
            db.commit()
            db.refresh(record)

        # Bloquear en Redis para efecto inmediato en el pipeline
        redis = await get_redis()
        await block_ip(redis, ip)
        logger.info(f"[IP_MANAGER] IP {ip} bloqueada por '{blocked_by}': {reason}")
        return record
    finally:
        db.close()


async def unblock_ip_service(ip: str) -> bool:
    """
    Desbloquea una IP: la elimina del SET de Redis y la marca inactiva en SQLite.
    """
    db: Session = SessionLocal()
    try:
        record = db.query(BlockedIP).filter_by(ip_address=ip, is_active=True).first()
        if not record:
            return False

        record.is_active = False
        db.commit()

        redis = await get_redis()
        await unblock_ip(redis, ip)
        logger.info(f"[IP_MANAGER] IP {ip} desbloqueada.")
        return True
    finally:
        db.close()


async def sync_redis_blocklist():
    """
    Al iniciar la app, sincroniza el SET de Redis con las IPs activas en SQLite.
    Garantiza que un reinicio no pierda el estado de bloqueo.
    """
    db: Session = SessionLocal()
    try:
        active_ips = db.query(BlockedIP).filter_by(is_active=True).all()
        if not active_ips:
            return

        redis = await get_redis()
        for blocked in active_ips:
            await block_ip(redis, blocked.ip_address)

        logger.info(f"[IP_MANAGER] Redis sincronizado con {len(active_ips)} IPs bloqueadas desde DB.")
    finally:
        db.close()
