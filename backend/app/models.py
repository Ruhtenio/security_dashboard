from sqlalchemy import Column, Integer, String, DateTime, Text, Boolean, Float
from sqlalchemy.sql import func
from app.database import Base


class AttackEvent(Base):
    """Records every blocked/detected security event."""
    __tablename__ = "attack_events"

    id = Column(Integer, primary_key=True, index=True)
    ip_address = Column(String(45), index=True, nullable=False)
    attack_type = Column(String(50), nullable=False)  # "BLOCKED_IP", "RATE_LIMIT", "WAF"
    rule_triggered = Column(String(100), nullable=True)  # WAF rule name e.g. "SQL_INJECTION"
    path = Column(String(500), nullable=True)
    method = Column(String(10), nullable=True)
    user_agent = Column(Text, nullable=True)
    payload_snippet = Column(Text, nullable=True)  # first 500 chars of suspicious payload
    severity = Column(String(20), default="MEDIUM")  # LOW / MEDIUM / HIGH / CRITICAL
    country = Column(String(5), nullable=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), index=True)


class BlockedIP(Base):
    """Persistent store of blocked IP addresses."""
    __tablename__ = "blocked_ips"

    id = Column(Integer, primary_key=True, index=True)
    ip_address = Column(String(45), unique=True, index=True, nullable=False)
    reason = Column(String(255), nullable=True)
    blocked_by = Column(String(50), default="system")  # "system" | "admin"
    attack_count = Column(Integer, default=1)
    is_active = Column(Boolean, default=True, index=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)  # None = permanent
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class RateLimitConfig(Base):
    """Configurable rate limit settings per route or global."""
    __tablename__ = "rate_limit_configs"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)  # e.g. "global" or "/api/login"
    requests = Column(Integer, nullable=False, default=100)
    window_seconds = Column(Integer, nullable=False, default=60)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
