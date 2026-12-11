#!/usr/bin/env bash
# Checks a running server: the health route, and a tool call that reads the live portfolio.
#   ./smoke.sh https://mcp.akoskappel.dev
set -euo pipefail
url=${1:?usage: smoke.sh <base-url>}

if [[ "$(curl -fsS "$url/health")" != ok ]]; then
  echo "Health check failed: $url/health" >&2
  exit 1
fi

# Stateless server: a tool call needs no initialize request first.
response=$(curl -fsS "$url/mcp" \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"list_pages","arguments":{}}}')
if [[ "$response" != *'"slug"'* ]]; then
  echo "list_pages returned no pages: $response" >&2
  exit 1
fi
echo "Smoke test passed: $url"
