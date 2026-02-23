# weather_server.py
from mcp.server.fastmcp import FastMCP

# Create FastMCP server instance
mcp = FastMCP("weather-server")


@mcp.tool()
def get_current_weather(location: str) -> str:
    """
    Return dummy weather for a location.
    """
    return f"The weather in {location} is 72°F and sunny (dummy data)."


def main():
    # Run this MCP server over stdio
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
