"""The log line format every service in the stack shares, and its trace id."""

import io
import json
import logging
import re
from collections.abc import Generator

import pytest
from opentelemetry._logs import SeverityNumber
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk._logs.export import InMemoryLogRecordExporter, SimpleLogRecordProcessor
from opentelemetry.sdk.trace import TracerProvider

from agent_stack.adapters.logs import (
    BASE_KEYS,
    JsonLineFormatter,
    OtlpLogHandler,
    configure_logging,
    severity,
)

HEX32 = re.compile(r"^[0-9a-f]{32}$")
HEX16 = re.compile(r"^[0-9a-f]{16}$")


@pytest.fixture
def logger() -> Generator[tuple[logging.Logger, io.StringIO]]:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonLineFormatter("shootout"))
    log = logging.getLogger("test.logs")
    log.addHandler(handler)
    log.setLevel(logging.DEBUG)
    log.propagate = False
    yield log, stream
    log.removeHandler(handler)


def lines(stream: io.StringIO) -> list[dict[str, object]]:
    return [json.loads(line) for line in stream.getvalue().splitlines()]


def test_a_line_is_one_json_object_with_the_base_keys_first(
    logger: tuple[logging.Logger, io.StringIO],
) -> None:
    log, stream = logger
    log.info("agent run %s", "finished", extra={"fields": {"run_id": "r-1", "steps": 3}})
    [line] = lines(stream)
    assert tuple(line)[: len(BASE_KEYS)] == BASE_KEYS
    assert line["message"] == "agent run finished"
    assert line["level"] == "info"
    assert line["service"] == "shootout"
    assert line["logger"] == "test.logs"
    assert line["run_id"] == "r-1"
    assert line["steps"] == 3
    assert re.match(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}\+00:00$", str(line["time"]))


def test_inside_a_span_the_line_carries_its_trace_and_span_id(
    logger: tuple[logging.Logger, io.StringIO],
) -> None:
    log, stream = logger
    tracer = TracerProvider().get_tracer("test")
    with tracer.start_as_current_span("stack tour") as span:
        log.info("trace started")
        context = span.get_span_context()
    [line] = lines(stream)
    assert line["trace_id"] == format(context.trace_id, "032x")
    assert line["span_id"] == format(context.span_id, "016x")
    assert HEX32.match(str(line["trace_id"]))
    assert HEX16.match(str(line["span_id"]))


def test_outside_a_trace_the_ids_are_null_not_missing(
    logger: tuple[logging.Logger, io.StringIO],
) -> None:
    log, stream = logger
    log.warning("no trace here")
    [line] = lines(stream)
    assert line["trace_id"] is None
    assert line["span_id"] is None


def test_a_field_cannot_overwrite_a_base_key(logger: tuple[logging.Logger, io.StringIO]) -> None:
    log, stream = logger
    log.info("real", extra={"fields": {"message": "fake", "trace_id": "0" * 32, "tool": "x"}})
    [line] = lines(stream)
    assert line["message"] == "real"
    assert line["trace_id"] is None
    assert line["tool"] == "x"


def test_an_exception_is_one_line_with_the_traceback_in_error(
    logger: tuple[logging.Logger, io.StringIO],
) -> None:
    log, stream = logger
    try:
        raise ValueError("boom")
    except ValueError:
        log.exception("tool call failed")
    assert len(stream.getvalue().splitlines()) == 1
    [line] = lines(stream)
    assert line["level"] == "error"
    assert "ValueError: boom" in str(line["error"])


def test_levels_map_to_otel_severities() -> None:
    assert severity(logging.DEBUG) == SeverityNumber.DEBUG
    assert severity(logging.INFO) == SeverityNumber.INFO
    assert severity(logging.WARNING) == SeverityNumber.WARN
    assert severity(logging.ERROR) == SeverityNumber.ERROR
    assert severity(logging.CRITICAL) == SeverityNumber.FATAL


def test_the_otlp_handler_sends_the_record_with_its_trace_context() -> None:
    exporter = InMemoryLogRecordExporter()
    provider = LoggerProvider()
    provider.add_log_record_processor(SimpleLogRecordProcessor(exporter))
    log = logging.getLogger("test.otlp")
    handler = OtlpLogHandler(provider)
    log.addHandler(handler)
    log.propagate = False
    try:
        with TracerProvider().get_tracer("test").start_as_current_span("tape replay") as span:
            log.warning("no recording", extra={"fields": {"key": "ab12", "hits": 0, "ids": [1]}})
            trace_id = span.get_span_context().trace_id
    finally:
        log.removeHandler(handler)
    [record] = [r.log_record for r in exporter.get_finished_logs()]
    assert record.trace_id == trace_id
    assert record.body == "no recording"
    assert record.severity_number == SeverityNumber.WARN
    assert dict(record.attributes or {}) == {"key": "ab12", "hits": 0, "ids": "[1]"}


def test_configure_logging_replaces_handlers_and_quiets_http_clients(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("OTEL_EXPORTER_OTLP_ENDPOINT", raising=False)
    root = logging.getLogger()
    saved, saved_level = list(root.handlers), root.level
    stream = io.StringIO()
    try:
        configure_logging("tape", stream=stream)
        configure_logging("tape", level="warning", stream=stream)
        assert len(root.handlers) == 1
        logging.getLogger("any.library").warning("from a library")
        logging.getLogger("any.library").info("below the level")
        logging.getLogger("httpx").info("HTTP Request: GET /healthz")
    finally:
        root.handlers[:] = saved
        root.setLevel(saved_level)
    [line] = lines(stream)
    assert line["service"] == "tape"
    assert line["message"] == "from a library"
