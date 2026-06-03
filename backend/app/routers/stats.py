from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, text
from datetime import datetime, timedelta, timezone

from app.database import get_db
from app.models import AttackEvent, BlockedIP
from app.schemas import DashboardStats, AttackTypeCount, HourlyCount

router = APIRouter(prefix="/api/stats", tags=["Estadísticas"])


@router.get("", response_model=DashboardStats)
def get_stats(db: Session = Depends(get_db)):
    """
    Estadísticas para el dashboard principal:
    - Ataques de hoy por tipo
    - Total IPs bloqueadas activas
    - Serie temporal de las últimas 24h
    - Top 5 IPs atacantes
    """
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    last_24h = now - timedelta(hours=24)

    # Totales del día de hoy
    total_today = db.query(AttackEvent).filter(AttackEvent.timestamp >= today_start).count()
    rate_limit_today = db.query(AttackEvent).filter(
        AttackEvent.timestamp >= today_start,
        AttackEvent.attack_type == "RATE_LIMIT"
    ).count()
    waf_today = db.query(AttackEvent).filter(
        AttackEvent.timestamp >= today_start,
        AttackEvent.attack_type == "WAF"
    ).count()
    total_blocked_ips = db.query(BlockedIP).filter(BlockedIP.is_active == True).count()

    # Ataques agrupados por tipo (últimas 24h)
    by_type_rows = db.query(
        AttackEvent.attack_type,
        func.count(AttackEvent.id).label("count")
    ).filter(AttackEvent.timestamp >= last_24h).group_by(AttackEvent.attack_type).all()

    attacks_by_type = [
        AttackTypeCount(attack_type=row.attack_type, count=row.count)
        for row in by_type_rows
    ]

    # Serie temporal por hora (últimas 24h) — compatible con SQLite
    hourly_rows = db.execute(
        text("""
            SELECT strftime('%Y-%m-%dT%H:00:00', timestamp) AS hour, COUNT(*) AS count
            FROM attack_events
            WHERE timestamp >= :cutoff
            GROUP BY strftime('%Y-%m-%dT%H:00:00', timestamp)
            ORDER BY hour ASC
        """),
        {"cutoff": last_24h.isoformat()},
    ).fetchall()

    attacks_last_24h = [HourlyCount(hour=row[0], count=row[1]) for row in hourly_rows]

    # Top 5 IPs con más ataques
    top_ips_rows = db.query(
        AttackEvent.ip_address,
        func.count(AttackEvent.id).label("count")
    ).filter(
        AttackEvent.timestamp >= last_24h
    ).group_by(AttackEvent.ip_address).order_by(
        func.count(AttackEvent.id).desc()
    ).limit(5).all()

    top_attacker_ips = [{"ip": row.ip_address, "count": row.count} for row in top_ips_rows]

    return DashboardStats(
        total_attacks_today=total_today,
        total_blocked_ips=total_blocked_ips,
        rate_limit_hits_today=rate_limit_today,
        waf_blocks_today=waf_today,
        attacks_by_type=attacks_by_type,
        attacks_last_24h=attacks_last_24h,
        top_attacker_ips=top_attacker_ips,
    )
