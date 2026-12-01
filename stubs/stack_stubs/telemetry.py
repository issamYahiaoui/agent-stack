"""OpenTelemetry for the stubs. Off unless OTEL_EXPORTER_OTLP_ENDPOINT is set."""

import os
from collections.abc import Generator, Mapping
from contextlib import contextmanager

from opentelemetry import propagate, trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import Span, SpanKind

_configured = False


def setup(service_name: str) -> None:
    global _configured  # noqa: PLW0603 - the SDK provider is process-wide by design
    if _configured or not os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        return
    provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
    _configured = True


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


def outgoing_headers() -> dict[str, str]:
    carrier: dict[str, str] = {}
    propagate.inject(carrier)
    return carrier
