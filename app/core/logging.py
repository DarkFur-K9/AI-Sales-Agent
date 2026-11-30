import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any, Dict


# Keys that must be masked in structured logs
SENSITIVE_KEYS = {
    "api_key",
    "access_token",
    "secret",
    "password",
    "token",
    "authorization",
    "groq_api_key",
    "whatsapp_access_token",
    "meta_app_secret",
}


def sanitize_data(data: Any) -> Any:
    """Recursively sanitize sensitive values in log payloads."""
    if isinstance(data, dict):
        sanitized = {}
        for key, value in data.items():
            if any(sensitive in key.lower() for sensitive in SENSITIVE_KEYS):
                sanitized[key] = "***REDACTED***"
            else:
                sanitized[key] = sanitize_data(value)
        return sanitized
    if isinstance(data, list):
        return [sanitize_data(item) for item in data]
    return data


class JSONFormatter(logging.Formatter):
    """Structured JSON formatter with secret sanitization and UTC timestamps."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # Include extra attributes if present
        if hasattr(record, "extra") and isinstance(record.extra, dict):
            log_entry["extra"] = sanitize_data(record.extra)

        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_entry)


def setup_logging(debug: bool = False) -> logging.Logger:
    """Configure structured logger for application."""
    root_logger = logging.getLogger()
    log_level = logging.DEBUG if debug else logging.INFO
    root_logger.setLevel(log_level)

    # Avoid duplicate handlers if re-initialized
    if not root_logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JSONFormatter())
        root_logger.addHandler(handler)

    return logging.getLogger("casagrand")
