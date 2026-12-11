import os

from fastmcp import FastMCP

mcp = FastMCP("portfolio")


@mcp.tool
def ping() -> str:
    """Check that the server is reachable."""
    return "pong"


def main() -> None:
    mcp.run(
        transport="http",
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
    )
