import json
import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import AttackEvent, BlockedIP
from app.redis_client import get_redis, publish_event, block_ip

logger = logging.getLogger(__name__)


async def log_attack(
    ip_address: str,
    attack_type: str,
    path: Optional[str] = None,
    method: Optional[str] = None,
    user_agent: Optional[str] = None,
    payload_snippet: Optional[str] = None,
    rule_triggered: Optional[str] = None,
    severity: str = "MEDIUM",
) -> Optional[AttackEvent]:
    """
    Persiste un evento de ataque en SQLite y lo publica al canal Redis pub/sub
    para que el WebSocket lo retransmita en tiempo real al dashboard.
    """
    db: Session = SessionLocal()
    event = None
    try:
        event = AttackEvent(
            ip_address=ip_address,
            attack_type=attack_type,
            rule_triggered=rule_triggered,
            path=path,
            method=method,
            user_agent=user_agent,
            payload_snippet=payload_snippet,
            severity=severity,
        )
        db.add(event)
        db.commit()
        db.refresh(event)

        # Actualizar contador de ataques en la tabla de IPs bloqueadas si existe
        blocked = db.query(BlockedIP).filter_by(ip_address=ip_address, is_active=True).first()
        if blocked:
            blocked.attack_count += 1
            db.commit()

        # Publicar evento en tiempo real vía Redis pub/sub
        event_payload = {
            "event_id": event.id,
            "ip_address": ip_address,
            "attack_type": attack_type,
            "rule_triggered": rule_triggered,
            "severity": severity,
            "path": path,
            "method": method,
            "timestamp": event.timestamp.isoformat() if event.timestamp else datetime.now(timezone.utc).isoformat(),
        }
        redis = await get_redis()
        await publish_event(redis, json.dumps(event_payload))
        logger.info(f"[LOGGER] Evento registrado: {attack_type} de {ip_address}")
        return event

    except Exception as e:
        logger.error(f"[LOGGER] Error al registrar ataque: {e}")
        db.rollback()
    finally:
        db.close()

    return event
