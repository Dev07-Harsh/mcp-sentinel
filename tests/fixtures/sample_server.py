"""Minimal FastMCP test server for integration testing.

Provides simple tools with various input types for testing
MCPSentinel's discovery, generation, and execution pipeline.
"""

from fastmcp import FastMCP

mcp = FastMCP("test-server")


@mcp.tool()
def add(a: int, b: int) -> str:
    """Add two numbers together.

    Args:
        a: First number.
        b: Second number.

    Returns:
        The sum as a string.
    """
    return str(a + b)


@mcp.tool()
def greet(name: str, greeting: str = "Hello") -> str:
    """Greet a person.

    Args:
        name: The person's name.
        greeting: Optional greeting word.

    Returns:
        A greeting message.
    """
    return f"{greeting}, {name}!"


@mcp.tool()
def search(query: str, limit: int = 10, category: str = "all") -> str:
    """Search for items.

    Args:
        query: Search query string.
        limit: Maximum results to return (1-100).
        category: Category to filter by.

    Returns:
        Search results summary.
    """
    if not query:
        raise ValueError("Query cannot be empty")
    return f"Found {min(limit, 5)} results for '{query}' in '{category}'"


if __name__ == "__main__":
    mcp.run()
