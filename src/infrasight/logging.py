import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

import structlog


def redact_sensitive(logger, method_name, event):
    """Defense in depth for structured fields; callers never log bodies or secrets."""

    def clean(value):
        if isinstance(value, dict):
            return {
                key: "[REDACTED]"
                if str(key).lower() in {"authorization", "authorization_header"}
                or any(
                    marker in str(key).lower()
                    for marker in (
                        "password",
                        "secret",
                        "token",
                        "api_key",
                        "headers",
                        "request_body",
                        "database_url",
                    )
                )
                else clean(item)
                for key, item in value.items()
            }
        if isinstance(value, (list, tuple)):
            return [clean(item) for item in value]
        return value

    return clean(event)


def configure_logging(level: str, log_file: str | None = None) -> None:
    logging.basicConfig(format="%(message)s", stream=sys.stdout, level=level, force=True)
    if log_file:
        destination = Path(log_file)
        destination.parent.mkdir(parents=True, exist_ok=True)
        logging.getLogger().addHandler(
            RotatingFileHandler(destination, maxBytes=5_000_000, backupCount=3, encoding="utf-8")
        )
    shared = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        redact_sensitive,
    ]
    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            redact_sensitive,
            structlog.processors.JSONRenderer(),
        ],
    )
    for handler in logging.getLogger().handlers:
        handler.setFormatter(formatter)
    structlog.configure(
        processors=[*shared, structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
