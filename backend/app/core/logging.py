import json
import logging
import re
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

request_id_ctx: ContextVar[str | None] = ContextVar("request_id", default=None)
user_id_ctx: ContextVar[str | None] = ContextVar("user_id", default=None)
scan_id_ctx: ContextVar[str | None] = ContextVar("scan_id", default=None)
delivery_id_ctx: ContextVar[str | None] = ContextVar("delivery_id", default=None)
job_id_ctx: ContextVar[str | None] = ContextVar("job_id", default=None)

SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"AIza[0-9A-Za-z_-]{20,}"), "AIza****[REDACTED]"),
    (re.compile(r"sk-ant-[0-9A-Za-z_-]{12,}"), "sk-ant-****[REDACTED]"),
    (re.compile(r"sk-or-[0-9A-Za-z_-]{12,}"), "sk-or-****[REDACTED]"),
    (re.compile(r"gsk_[0-9A-Za-z_-]{12,}"), "gsk_****[REDACTED]"),
    (re.compile(r"sk-[0-9A-Za-z_-]{16,}"), "sk-****[REDACTED]"),
    (re.compile(r"sk_(?:live|test)_[0-9A-Za-z]{12,}"), "sk_****[REDACTED]"),
    (re.compile(r"gh[pousr]_[0-9A-Za-z]{16,}"), "gh*_****[REDACTED]"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AKIA****[REDACTED]"),
    (re.compile(r"xox[baprs]-[0-9A-Za-z-]{10,}"), "xox*-****[REDACTED]"),
    (
        re.compile(r"-----BEGIN [A-Z ]+ PRIVATE KEY-----[\s\S]+?-----END [A-Z ]+ PRIVATE KEY-----"),
        "[REDACTED_PRIVATE_KEY]",
    ),
    (
        re.compile(r"(?i)Bearer\s+[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+"),
        "Bearer [REDACTED_JWT]",
    ),
)


def redact_secrets(text: str) -> str:
    """Scrub known credential and token formats from text before logging or output."""
    sanitized = text
    for pattern, replacement in SECRET_PATTERNS:
        sanitized = pattern.sub(replacement, sanitized)
    return sanitized


class SecretRedactionFilter(logging.Filter):
    """Logging filter that scrubs credentials from log messages and arguments."""

    def filter(self, record: logging.LogRecord) -> bool:
        rendered = record.getMessage()
        record.msg = redact_secrets(rendered)
        record.args = ()
        for attr in ("request_id", "user_id", "scan_id", "delivery_id", "job_id"):
            val = getattr(record, attr, None)
            if isinstance(val, str):
                setattr(record, attr, redact_secrets(val))
        return True


class JsonLogFormatter(logging.Formatter):
    """Formats logs as structured single-line JSON for observability."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "request_id": getattr(record, "request_id", None) or request_id_ctx.get(),
            "user_id": getattr(record, "user_id", None) or user_id_ctx.get(),
            "scan_id": getattr(record, "scan_id", None) or scan_id_ctx.get(),
            "delivery_id": getattr(record, "delivery_id", None) or delivery_id_ctx.get(),
            "job_id": getattr(record, "job_id", None) or job_id_ctx.get(),
            "message": redact_secrets(record.getMessage()),
        }
        if record.exc_info:
            payload["exception"] = redact_secrets(self.formatException(record.exc_info))
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger with structured JSON output and secret redaction."""
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    handler = logging.StreamHandler()
    handler.setFormatter(JsonLogFormatter())
    handler.addFilter(SecretRedactionFilter())

    root_logger.handlers.clear()
    root_logger.addHandler(handler)
