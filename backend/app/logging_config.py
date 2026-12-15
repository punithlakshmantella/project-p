"""Structured JSON logging with optional CloudWatch Logs handler."""

import json
import logging
import sys
from datetime import UTC, datetime

from app.config import Settings


class JsonFormatter(logging.Formatter):
    """Formats log records as single-line JSON for log aggregation."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        # Include structured fields attached via `extra={"fields": ...}`
        fields = getattr(record, "fields", None)
        if isinstance(fields, dict):
            payload.update(fields)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(settings: Settings) -> logging.Logger:
    """Configure root/app loggers and optionally attach CloudWatch watchtower handler."""
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    root = logging.getLogger()
    root.setLevel(level)

    # Clear existing handlers to avoid duplicate output on reload/tests
    root.handlers.clear()

    console = logging.StreamHandler(sys.stdout)
    console.setLevel(level)
    console.setFormatter(JsonFormatter())
    root.addHandler(console)

    if settings.cloudwatch_logs_enabled:
        try:
            import boto3
            import watchtower

            cw_client = boto3.client("logs", region_name=settings.aws_region)
            cw_handler = watchtower.CloudWatchLogHandler(
                boto3_client=cw_client,
                log_group_name=settings.cloudwatch_log_group,
                create_log_group=True,
            )
            cw_handler.setLevel(level)
            cw_handler.setFormatter(JsonFormatter())
            root.addHandler(cw_handler)
        except Exception as exc:  # pragma: no cover - optional AWS CloudWatch setup
            logging.getLogger("app").warning(
                "CloudWatch logging disabled due to setup error",
                extra={"fields": {"error": str(exc)}},
            )

    return logging.getLogger("app")
