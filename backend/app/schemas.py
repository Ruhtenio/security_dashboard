from pydantic import BaseModel, IPvAnyAddress
from typing import Optional, List
from datetime import datetime


# ─── Attack Events ─────────────────────────────────────────────────────────────

class AttackEventOut(BaseModel):
    id: int
    ip_address: str
    attack_type: str
    rule_triggered: Optional[str]
    path: Optional[str]
    method: Optional[str]
    user_agent: Optional[str]
    payload_snippet: Optional[str]
    severity: str
    country: Optional[str]
    timestamp: datetime

    class Config:
        from_attributes = True


class AttackEventPage(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[AttackEventOut]


# ─── Blocked IPs ───────────────────────────────────────────────────────────────

class BlockIPRequest(BaseModel):
    ip_address: str
    reason: Optional[str] = "Manual block"
    blocked_by: Optional[str] = "admin"


class BlockedIPOut(BaseModel):
    id: int
    ip_address: str
    reason: Optional[str]
    blocked_by: str
    attack_count: int
    is_active: bool
    expires_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


# ─── Rate Limits ───────────────────────────────────────────────────────────────

class RateLimitConfigOut(BaseModel):
    id: int
    name: str
    requests: int
    window_seconds: int
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


class RateLimitConfigUpdate(BaseModel):
    requests: Optional[int] = None
    window_seconds: Optional[int] = None
    is_active: Optional[bool] = None


# ─── Dashboard Stats ───────────────────────────────────────────────────────────

class AttackTypeCount(BaseModel):
    attack_type: str
    count: int


class HourlyCount(BaseModel):
    hour: str
    count: int


class DashboardStats(BaseModel):
    total_attacks_today: int
    total_blocked_ips: int
    rate_limit_hits_today: int
    waf_blocks_today: int
    attacks_by_type: List[AttackTypeCount]
    attacks_last_24h: List[HourlyCount]
    top_attacker_ips: List[dict]


# ─── WebSocket Events ──────────────────────────────────────────────────────────

class SecurityEvent(BaseModel):
    event_id: int
    ip_address: str
    attack_type: str
    rule_triggered: Optional[str]
    severity: str
    path: Optional[str]
    timestamp: str
