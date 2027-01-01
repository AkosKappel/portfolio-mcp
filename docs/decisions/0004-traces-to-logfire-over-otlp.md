# 0004: Traces to Logfire over plain OTLP

*Status: Accepted · Date: 2026-12-11*

## Context

Each job match should leave a trace: the model requests with their tokens, the MCP tool calls, and the run's totals with an estimated cost. The home server has no tracing backend; Grafana with Prometheus and Loki was turned down for its RAM use (infra decision 0003).

## Options

- **Logfire free tier:** hosted by Pydantic, accepts standard OTLP with a project API key (Send telemetry) in the `Authorization` header, no RAM on the home server, a trace view made for Pydantic AI.
- **Jaeger all-in-one on the home server:** no account, but 100 to 200 MB more RAM, and in-memory traces are lost on every restart.
- **Logs only:** a log line per match, no traces.

## Decision

Logfire, through the plain OpenTelemetry SDK and OTLP exporter rather than the Logfire SDK: the backend is the standard `OTEL_EXPORTER_OTLP_*` settings, so it can change without a code change. Pydantic AI and FastMCP emit their own spans; a `job match` span is their parent and holds the totals and the cost.

## Consequences

- Job description text stays out of the traces (`include_content=False`), since visitors write it; the numbers stay in. Error messages and stack traces can quote it, so the exporter removes them and keeps the error type.
- Cost is an estimate at the providers' paid list prices (genai-prices). The free tiers in use charge nothing, so it shows what the traffic would cost, not a bill.
- Without the endpoint setting nothing is exported, so tests, local runs and CI need no token.
- A one-line log per match (model, requests, tokens, cost) keeps the basics visible without Logfire.
