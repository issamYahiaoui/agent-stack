"""OpenTelemetry for the stubs. Off unless OTEL_EXPORTER_OTLP_ENDPOINT is set."""

import os
from collections.abc import Generator, Mapping
from contextlib import contextmanager

from opentelemetry import context, propagate, trace
from opentelemetry._logs import Logger
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import Span, SpanKind, Status, StatusCode

_configured = False


def enabled() -> bool:
    return bool(os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"))


def setup(service_name: str) -> None:
    global _configured  # noqa: PLW0603 - the SDK provider is process-wide by design
    if _configured or not enabled():
        return
    provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
    _configured = True


@contextmanager
def event_logger(service_name: str) -> Generator[Logger | None]:
    """An OTLP logger for events, flushed on exit; None when telemetry is off."""
    if not enabled():
        yield None
        return
    provider = LoggerProvider(resource=Resource.create({"service.name": service_name}))
    provider.add_log_record_processor(BatchLogRecordProcessor(OTLPLogExporter()))
    try:
        yield provider.get_logger("stack-stubs")
    finally:
        provider.shutdown()


def tracer() -> trace.Tracer:
    return trace.get_tracer("stack-stubs")


@contextmanager
def server_span(name: str, headers: Mapping[str, str], **attributes: str | int) -> Generator[Span]:
    """A server span that continues the caller's W3C trace context."""
    context = propagate.extract(dict(headers))
    with tracer().start_as_current_span(
        name, context=context, kind=SpanKind.SERVER, attributes=attributes
    ) as span:
        yield span


@contextmanager
def continued(carrier: Mapping[str, object] | None) -> Generator[None]:
    """Join the caller's trace from a W3C carrier (MCP `_meta`) without opening a span,
    so log lines carry the caller's trace id."""
    values = {k: v for k, v in (carrier or {}).items() if isinstance(v, str)}
    token = context.attach(propagate.extract(values))
    try:
        yield
    finally:
        context.detach(token)


def outgoing_headers() -> dict[str, str]:
    carrier: dict[str, str] = {}
    propagate.inject(carrier)
    return carrier


def mark_error(span: Span, error: Exception) -> None:
    """A failed operation: error status and `error.type`, as the GenAI conventions ask.

    Beacon counts spans by status, so this is what its tool error rate is made of.
    """
    span.set_status(Status(StatusCode.ERROR, str(error)))
    span.set_attribute("error.type", type(error).__qualname__)
