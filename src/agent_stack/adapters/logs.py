"""Structured logs: one JSON object per line on stderr, each carrying the current trace id.

With OTEL_EXPORTER_OTLP_ENDPOINT set, the same records also go to Beacon over OTLP. Loki keeps
the trace id of each record beside the line, and Grafana turns it into a link to the trace.

Log with the standard library and pass extra fields under `fields`:

    log.info("agent run finished", extra={"fields": {"run_id": run_id}})
"""

import atexit
import json
import logging
import os
import sys
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, TextIO

from opentelemetry import trace
from opentelemetry._logs import SeverityNumber
from opentelemetry.context import get_current
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.resources import Resource

FIELDS = "fields"
"""The `extra` key for a record's own fields."""

BASE_KEYS = ("time", "level", "service", "logger", "message", "trace_id", "span_id")
"""Every line has these keys, in this order; `trace_id` and `span_id` are null outside a trace."""

QUIET_LOGGERS = ("httpx", "httpx2", "httpcore")
"""Libraries that log every request at INFO; they log warnings only."""

_SEVERITY = (
    (logging.CRITICAL, SeverityNumber.FATAL),
    (logging.ERROR, SeverityNumber.ERROR),
    (logging.WARNING, SeverityNumber.WARN),
    (logging.INFO, SeverityNumber.INFO),
)


def current_ids() -> tuple[str | None, str | None]:
    """Trace and span id of the current span, as W3C hex, or (None, None) outside a trace."""
    context = trace.get_current_span().get_span_context()
    if not context.is_valid:
        return None, None
    return format(context.trace_id, "032x"), format(context.span_id, "016x")


def record_fields(record: logging.LogRecord) -> dict[str, Any]:
    """The fields passed as `extra={"fields": {...}}`, without any that shadow a base key."""
    fields: object = getattr(record, FIELDS, None)
    if not isinstance(fields, Mapping):
        return {}
    items: Mapping[object, object] = fields  # pyright: ignore[reportUnknownVariableType]
    return {str(k): v for k, v in items.items() if str(k) not in BASE_KEYS}


class JsonLineFormatter(logging.Formatter):
    """Formats a record as one JSON object. Runs in the logging thread, inside its trace."""

    def __init__(self, service: str) -> None:
        super().__init__()
        self._service = service

    def format(self, record: logging.LogRecord) -> str:
        trace_id, span_id = current_ids()
        line: dict[str, Any] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname.lower(),
            "service": self._service,
            "logger": record.name,
            "message": record.getMessage(),
            "trace_id": trace_id,
            "span_id": span_id,
            **record_fields(record),
        }
        if record.exc_info:
            line["error"] = self.formatException(record.exc_info)
        return json.dumps(line, default=str, ensure_ascii=False)


class OtlpLogHandler(logging.Handler):
    """Sends each record through the OpenTelemetry Logs API, with the current trace context."""

    def __init__(self, provider: LoggerProvider) -> None:
        super().__init__()
        self._provider = provider

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._provider.get_logger(record.name).emit(
                timestamp=int(record.created * 1e9),
                context=get_current(),
                severity_number=severity(record.levelno),
                severity_text=record.levelname,
                body=record.getMessage(),
                attributes={k: _attribute(v) for k, v in record_fields(record).items()},
            )
        except Exception:
            self.handleError(record)


def severity(level: int) -> SeverityNumber:
    return next((number for floor, number in _SEVERITY if level >= floor), SeverityNumber.DEBUG)


def _attribute(value: object) -> str | bool | int | float:
    if isinstance(value, str | bool | int | float):
        return value
    return json.dumps(value, default=str)


def configure_logging(
    service: str, *, level: int | str = logging.INFO, stream: TextIO | None = None
) -> None:
    """Route every logger in the process to JSON lines on `stream` (stderr) and, when telemetry
    is on, to Beacon over OTLP. Replaces handlers set before, so calling it again is safe."""
    root = logging.getLogger()
    for handler in list(root.handlers):
        root.removeHandler(handler)
    lines = logging.StreamHandler(stream or sys.stderr)
    lines.setFormatter(JsonLineFormatter(service))
    root.addHandler(lines)
    if os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        provider = LoggerProvider(resource=Resource.create({"service.name": service}))
        provider.add_log_record_processor(BatchLogRecordProcessor(OTLPLogExporter()))
        root.addHandler(OtlpLogHandler(provider))
        atexit.register(provider.shutdown)
    root.setLevel(level.upper() if isinstance(level, str) else level)
    for name in QUIET_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)
