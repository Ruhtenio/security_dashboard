from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc
from typing import Optional

from app.database import get_db
from app.models import AttackEvent
from app.schemas import AttackEventPage, AttackEventOut

router = APIRouter(prefix="/api/attacks", tags=["Ataques"])


@router.get("", response_model=AttackEventPage)
def list_attacks(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    attack_type: Optional[str] = None,
    severity: Optional[str] = None,
    ip_address: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Lista los eventos de ataque registrados con filtros y paginación."""
    query = db.query(AttackEvent).order_by(desc(AttackEvent.timestamp))

    if attack_type:
        query = query.filter(AttackEvent.attack_type == attack_type.upper())
    if severity:
        query = query.filter(AttackEvent.severity == severity.upper())
    if ip_address:
        query = query.filter(AttackEvent.ip_address == ip_address)

    total = query.count()
    items = query.offset((page - 1) * page_size).limit(page_size).all()

    return AttackEventPage(total=total, page=page, page_size=page_size, items=items)


@router.get("/{attack_id}", response_model=AttackEventOut)
def get_attack(attack_id: int, db: Session = Depends(get_db)):
    """Obtiene el detalle de un evento de ataque por ID."""
    from fastapi import HTTPException
    event = db.query(AttackEvent).filter(AttackEvent.id == attack_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Evento no encontrado")
    return event
