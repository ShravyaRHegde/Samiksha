"""Structured logging with automatic secret redaction."""

import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Iterable

_KEY_QUERY_RE = re.compile(r"(key|api_key|token)=([^&\s]+)", re.IGNORECASE)


class SecretRedactionFilter(logging.Filter):
    """Mask known secrets and query-string API keys from log records."""

    def __init__(self, secrets: Iterable[str] = ()) -> None:
        super().__init__()
        self._secrets = [s for s in secrets if s and len(s) >= 6]

    def _redact(self, text: str) -> str:
        redacted = _KEY_QUERY_RE.sub(r"\1=[REDACTED]", text)
        for secret in self._secrets:
            redacted = redacted.replace(secret, "[REDACTED]")
        return redacted

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = self._redact(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    self._redact(a) if isinstance(a, str) else a for a in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: self._redact(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
        return True


def configure_logging(log_level: str = "INFO", log_dir: str = "./logs", secrets: Iterable[str] = ()) -> None:
    """Configure root logger with console + rotating file output."""
    Path(log_dir).mkdir(parents=True, exist_ok=True)

    level = getattr(logging, log_level.upper(), logging.INFO)
    fmt = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    redactor = SecretRedactionFilter(secrets=secrets)

    root = logging.getLogger()
    root.setLevel(level)

    # Avoid duplicate handlers on reload/test runs
    if any(getattr(h, "_samiksha_handler", False) for h in root.handlers):
        return

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(fmt)
    console_handler.addFilter(redactor)
    console_handler._samiksha_handler = True  # type: ignore[attr-defined]

    file_handler = RotatingFileHandler(
        filename=Path(log_dir) / "samiksha.log",
        maxBytes=2 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(fmt)
    file_handler.addFilter(redactor)
    file_handler._samiksha_handler = True  # type: ignore[attr-defined]

    root.addHandler(console_handler)
    root.addHandler(file_handler)
