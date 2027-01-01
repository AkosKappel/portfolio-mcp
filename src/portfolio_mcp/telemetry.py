"""OpenTelemetry traces, exported over OTLP when OTEL_EXPORTER_OTLP_ENDPOINT is set.

The exporter reads the standard OTEL_* variables (endpoint, headers, service name), so the
backend is a setting: Logfire in production, see deploy/.env.example.
"""

import os
from collections.abc import Sequence

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace import Event, ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter, SpanExportResult
from opentelemetry.trace import Status
from pydantic_ai import Agent, InstrumentationSettings

ERROR_TEXT = {"exception.message", "exception.stacktrace"}


def without_error_text(span: ReadableSpan) -> ReadableSpan:
    return ReadableSpan(
        name=span.name,
        context=span.context,
        parent=span.parent,
        resource=span.resource,
        attributes=span.attributes,
        events=[
            Event(
                event.name,
                {k: v for k, v in (event.attributes or {}).items() if k not in ERROR_TEXT},
                event.timestamp,
            )
            for event in span.events
        ],
        links=span.links,
        kind=span.kind,
        status=Status(span.status.status_code),
        start_time=span.start_time,
        end_time=span.end_time,
        instrumentation_scope=span.instrumentation_scope,
    )


class WithoutErrorText(SpanExporter):
    """Exports failed spans with the type of the error only. Its message and stack trace can
    quote the job description: a provider repeats the prompt, a tool its rejected arguments.
    Every library records those on its own spans, so they are removed here, where all pass."""

    def __init__(self, exporter: SpanExporter) -> None:
        self._exporter = exporter

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        return self._exporter.export([without_error_text(span) for span in spans])

    def shutdown(self) -> None:
        self._exporter.shutdown()

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        return self._exporter.force_flush(timeout_millis)


def setup() -> None:
    if not os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        return
    provider = TracerProvider()
    provider.add_span_processor(BatchSpanProcessor(WithoutErrorText(OTLPSpanExporter())))
    trace.set_tracer_provider(provider)
    # Job descriptions come from visitors: keep the text out of traces, keep the numbers.
    Agent.instrument_all(InstrumentationSettings(include_content=False))
