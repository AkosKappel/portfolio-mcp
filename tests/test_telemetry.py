import pytest
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pydantic_ai.models.function import FunctionModel
from test_agent import search_then_answer

from portfolio_mcp.agent import match_job

pytestmark = pytest.mark.anyio


async def test_job_match_span_holds_totals_and_tool_calls(requests: list[str]) -> None:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    trace.set_tracer_provider(provider)

    await match_job("A backend role with FastAPI.", FunctionModel(search_then_answer))

    spans = exporter.get_finished_spans()
    root = next(span for span in spans if span.name == "job match")
    assert root.attributes["job_match.requests"] == 2
    assert root.attributes["job_match.matched"] == 1
    assert root.attributes["job_match.dropped_claims"] == 1
    assert "job_match.cost_usd" not in root.attributes  # a test model has no price
    tool_calls = [span for span in spans if "search" in span.name]
    assert tool_calls
    assert all(span.context.trace_id == root.context.trace_id for span in tool_calls)
