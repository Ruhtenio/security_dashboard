from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.models import BlockedIP
from app.schemas import BlockIPRequest, BlockedIPOut
from app.services.ip_manager import block_ip_service, unblock_ip_service

router = APIRouter(prefix="/api/blocked-ips", tags=["IPs Bloqueadas"])


@router.get("", response_model=List[BlockedIPOut])
def list_blocked_ips(active_only: bool = True, db: Session = Depends(get_db)):
    """Lista todas las IPs bloqueadas. Por defecto sólo las activas."""
    query = db.query(BlockedIP).order_by(BlockedIP.created_at.desc())
    if active_only:
        query = query.filter(BlockedIP.is_active == True)
    return query.all()


@router.post("", response_model=BlockedIPOut, status_code=201)
async def block_ip_endpoint(payload: BlockIPRequest, db: Session = Depends(get_db)):
    """Bloquea una IP manualmente. Toma efecto inmediatamente en Redis."""
    record = await block_ip_service(
        ip=payload.ip_address,
        reason=payload.reason or "Bloqueo manual",
        blocked_by=payload.blocked_by or "admin",
    )
    return record


@router.delete("/{ip_address}", status_code=200)
async def unblock_ip_endpoint(ip_address: str):
    """Desbloquea una IP. Toma efecto inmediatamente en Redis."""
    # Decodificar puntos en IP que puedan llegar codificados como %2E
    ip = ip_address.replace("%2E", ".")
    success = await unblock_ip_service(ip)
    if not success:
        raise HTTPException(status_code=404, detail=f"IP {ip} no encontrada o ya desbloqueada")
    return {"detail": f"IP {ip} desbloqueada correctamente"}


@router.get("/{ip_address}/exists")
async def check_ip_blocked(ip_address: str):
    """Comprueba si una IP está actualmente bloqueada (consulta Redis directo)."""
    from app.redis_client import get_redis, is_ip_blocked
    redis = await get_redis()
    blocked = await is_ip_blocked(redis, ip_address)
    return {"ip": ip_address, "is_blocked": blocked}
