"""Root span for the tour, exported over OTLP when OTEL_EXPORTER_OTLP_ENDPOINT is set."""

import logging
import os
from collections.abc import Generator
from contextlib import contextmanager

from opentelemetry import propagate
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

log = logging.getLogger(__name__)


class OtelTracing:
    def __init__(self, service_name: str = "stack") -> None:
        self._provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
        if os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
            self._provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
        self._tracer = self._provider.get_tracer("agent-stack")

    @contextmanager
    def root(self, name: str) -> Generator[str]:
        with self._tracer.start_as_current_span(name) as span:
            log.info("trace started", extra={"fields": {"span": name}})
            yield format(span.get_span_context().trace_id, "032x")
        self._provider.force_flush()

    def shutdown(self) -> None:
        self._provider.shutdown()


def current_headers() -> dict[str, str]:
    """W3C trace context of the current span, for outgoing requests."""
    carrier: dict[str, str] = {}
    propagate.inject(carrier)
    return carrier
