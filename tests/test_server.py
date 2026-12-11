import pytest
from fastmcp import Client

from portfolio_mcp.server import mcp

pytestmark = pytest.mark.anyio


async def test_ping() -> None:
    async with Client(mcp) as client:
        result = await client.call_tool("ping")
    assert result.data == "pong"
