import re
from urllib.parse import unquote
import logging
from dataclasses import dataclass
from typing import Optional
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

logger = logging.getLogger(__name__)


@dataclass
class WAFRule:
    name: str
    pattern: re.Pattern
    severity: str
    description: str


# ─── Ruleset OWASP Top 10 ─────────────────────────────────────────────────────

WAF_RULES: list[WAFRule] = [
    # SQL Injection
    WAFRule(
        name="SQL_INJECTION",
        pattern=re.compile(
            r"(\b(SELECT|INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|EXEC|EXECUTE|UNION|CAST|CONVERT)\b"
            r"|'.*?--"
            r"|'\s*(OR|AND)\s*'?\d"
            r"|;\s*(DROP|DELETE|INSERT|UPDATE)"
            r"|\bOR\b\s+\d+=\d+"
            r"|INFORMATION_SCHEMA"
            r"|SLEEP\s*\(\s*\d"
            r"|BENCHMARK\s*\()",
            re.IGNORECASE,
        ),
        severity="CRITICAL",
        description="Inyección SQL detectada",
    ),
    # XSS - Cross-Site Scripting
    WAFRule(
        name="XSS",
        pattern=re.compile(
            r"(<\s*script[\s>]"
            r"|javascript\s*:"
            r"|on\w+\s*=\s*[\"']"
            r"|<\s*iframe"
            r"|<\s*img[^>]+onerror"
            r"|document\s*\.\s*cookie"
            r"|eval\s*\("
            r"|alert\s*\("
            r"|String\.fromCharCode)",
            re.IGNORECASE,
        ),
        severity="HIGH",
        description="Cross-Site Scripting (XSS) detectado",
    ),
    # Path Traversal
    WAFRule(
        name="PATH_TRAVERSAL",
        pattern=re.compile(
            r"(\.\.[\\/]"
            r"|%2e%2e[\\/]"
            r"|%252e%252e"
            r"|\.\.%2f"
            r"|%2e%2e%2f"
            r"|/etc/passwd"
            r"|/etc/shadow"
            r"|/proc/self)",
            re.IGNORECASE,
        ),
        severity="HIGH",
        description="Path traversal detectado",
    ),
    # Command Injection
    WAFRule(
        name="COMMAND_INJECTION",
        pattern=re.compile(
            r"(;\s*(ls|cat|pwd|whoami|id|uname|ifconfig|nmap|curl|wget|bash|sh)\b"
            r"|\|\s*(ls|cat|bash|sh|cmd)\b"
            r"|`[^`]*`"
            r"|\$\([^)]*\)"
            r"|&&\s*(ls|cat|bash)"
            r"|\|\|\s*(ls|cat|bash))",
            re.IGNORECASE,
        ),
        severity="CRITICAL",
        description="Inyección de comandos detectada",
    ),
    # SSRF - Server-Side Request Forgery
    WAFRule(
        name="SSRF",
        pattern=re.compile(
            r"(http[s]?://(localhost|127\.0\.0\.1|0\.0\.0\.0|169\.254\.|10\.|172\.1[6-9]\.|172\.2[0-9]\.|172\.3[0-1]\.|192\.168\.)"
            r"|file:///"
            r"|dict://|gopher://|ftp://internal)",
            re.IGNORECASE,
        ),
        severity="HIGH",
        description="SSRF (Server-Side Request Forgery) detectado",
    ),
    # Log4Shell / Log4j
    WAFRule(
        name="LOG4SHELL",
        pattern=re.compile(
            r"\$\{(jndi|lower|upper|::-|env|sys|java):.*?\}",
            re.IGNORECASE,
        ),
        severity="CRITICAL",
        description="Intento de explotación Log4Shell detectado",
    ),
]


class WAFMiddleware(BaseHTTPMiddleware):
    """
    Tercera y última capa del pipeline de seguridad.
    Analiza URL, query params y body contra el ruleset WAF.
    Detecta y bloquea OWASP Top 10 + Log4Shell.
    """

    # Rutas excluidas del análisis WAF
    EXCLUDED_PATHS = {"/health", "/docs", "/openapi.json", "/redoc"}
    # Tamaño máximo del body a analizar (10 KB)
    MAX_BODY_SIZE = 10_240

    async def dispatch(self, request: Request, call_next):
        if request.url.path in self.EXCLUDED_PATHS:
            return await call_next(request)

        client_ip = getattr(request.state, "client_ip", request.client.host)

        # 1. Analizar path + query string descodificado (NO el host, para evitar falsos positivos SSRF)
        path_and_query = request.url.path
        if request.url.query:
            path_and_query += "?" + unquote(request.url.query)
        target = path_and_query
        matched_rule = self._scan(target)

        # 2. Analizar headers sospechosos
        # Excluir headers de routing/CORS que legítimamente contienen localhost en desarrollo
        EXCLUDED_HEADERS = {"origin", "referer", "host", "x-forwarded-host", "x-forwarded-for"}
        if not matched_rule:
            for header_name, header_val in request.headers.items():
                if header_name.lower() in EXCLUDED_HEADERS:
                    continue
                matched_rule = self._scan(header_val)
                if matched_rule:
                    break

        # 3. Analizar body (sólo si es texto y no demasiado grande)
        if not matched_rule:
            content_type = request.headers.get("content-type", "")
            if "application/json" in content_type or "application/x-www-form-urlencoded" in content_type:
                try:
                    body_bytes = await request.body()
                    if 0 < len(body_bytes) <= self.MAX_BODY_SIZE:
                        body_text = body_bytes.decode("utf-8", errors="ignore")
                        matched_rule = self._scan(body_text)
                except Exception:
                    pass

        if matched_rule:
            logger.warning(
                f"[WAF] Regla '{matched_rule.name}' disparada | "
                f"IP: {client_ip} | Path: {request.url.path} | "
                f"Severidad: {matched_rule.severity}"
            )
            await self._log_event(request, client_ip, matched_rule, target)

            # Auto-bloquear IPs con ataques CRITICAL
            if matched_rule.severity == "CRITICAL":
                await self._auto_block_ip(client_ip, matched_rule.name)

            return JSONResponse(
                status_code=403,
                content={
                    "error": "Forbidden",
                    "detail": f"Solicitud bloqueada por WAF: {matched_rule.description}",
                    "rule": matched_rule.name,
                    "severity": matched_rule.severity,
                    "type": "WAF",
                }
            )

        return await call_next(request)

    def _scan(self, text: str) -> Optional[WAFRule]:
        """Aplica todas las reglas WAF al texto dado. Retorna la primera coincidencia."""
        for rule in WAF_RULES:
            if rule.pattern.search(text):
                return rule
        return None

    async def _log_event(self, request: Request, ip: str, rule: WAFRule, payload: str):
        try:
            from app.services.attack_logger import log_attack
            await log_attack(
                ip_address=ip,
                attack_type="WAF",
                rule_triggered=rule.name,
                path=str(request.url.path),
                method=request.method,
                user_agent=request.headers.get("user-agent"),
                payload_snippet=payload[:500],
                severity=rule.severity,
            )
        except Exception as e:
            logger.error(f"Error al registrar evento WAF: {e}")

    async def _auto_block_ip(self, ip: str, reason: str):
        """Auto-bloquea IPs que disparan reglas CRITICAL."""
        try:
            from app.redis_client import get_redis, block_ip
            redis = await get_redis()
            await block_ip(redis, ip)
            logger.warning(f"[WAF] IP {ip} auto-bloqueada por regla CRITICAL: {reason}")
        except Exception as e:
            logger.error(f"Error al auto-bloquear IP {ip}: {e}")
