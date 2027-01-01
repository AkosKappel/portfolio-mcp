import contextlib
import json
from collections.abc import Callable

import pytest
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pydantic_ai import (
    Agent,
    InstrumentationSettings,
    ModelMessage,
    ModelResponse,
    RetryPromptPart,
    ToolCallPart,
)
from pydantic_ai.exceptions import AgentRunError, ModelHTTPError
from pydantic_ai.models.function import AgentInfo, FunctionModel
from test_agent import search_then_answer

from portfolio_mcp import telemetry
from portfolio_mcp.agent import match_job

pytestmark = pytest.mark.anyio

JOB_TEXT = "Zebrafish breeder"


@pytest.fixture(scope="module")
def traces() -> InMemorySpanExporter:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(telemetry.WithoutErrorText(exporter)))
    trace.set_tracer_provider(provider)
    return exporter


@pytest.fixture
def exporter(traces: InMemorySpanExporter) -> InMemorySpanExporter:
    traces.clear()
    return traces


async def test_job_match_span_holds_totals_and_tool_calls(
    requests: list[str], exporter: InMemorySpanExporter
) -> None:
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


def provider_repeats_the_prompt(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    raise ModelHTTPError(status_code=400, model_name="test", body={"prompt": JOB_TEXT})


def answer_never_fits(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    answer = json.dumps({"summary": "", "matched": JOB_TEXT, "missing": []})
    return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, answer)])


def fails_once_with(tool: str, arguments: dict) -> Callable[..., ModelResponse]:
    def model(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        if not any(isinstance(part, RetryPromptPart) for m in messages for part in m.parts):
            return ModelResponse(parts=[ToolCallPart(tool, arguments)])
        answer = json.dumps({"summary": JOB_TEXT, "matched": [], "missing": []})
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, answer)])

    return model


@pytest.mark.parametrize(
    "model",
    [
        provider_repeats_the_prompt,
        answer_never_fits,
        fails_once_with("search", {"query": JOB_TEXT * 20}),
        fails_once_with("search", {"query": [JOB_TEXT]}),
        fails_once_with("get_page", {"slug": JOB_TEXT}),
    ],
)
async def test_failures_keep_the_job_out_of_traces(
    requests: list[str],
    exporter: InMemorySpanExporter,
    monkeypatch: pytest.MonkeyPatch,
    model: Callable[..., ModelResponse],
) -> None:
    monkeypatch.setattr(
        Agent, "_instrument_default", InstrumentationSettings(include_content=False)
    )
    with contextlib.suppress(AgentRunError):
        await match_job(f"We need a {JOB_TEXT}.", FunctionModel(model))

    spans = exporter.get_finished_spans()
    assert any(event.attributes["exception.type"] for span in spans for event in span.events)
    for span in spans:
        assert JOB_TEXT not in span.to_json()
