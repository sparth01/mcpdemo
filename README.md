# MCP Demo

A collection of [Model Context Protocol (MCP)](https://modelcontextprotocol.io) server examples built with FastMCP.

## Projects

### weather/
MCP server and client demos.

**Servers:**
- `weather_server.py` — MCP server with a `get_current_weather` tool that returns weather for a given location
- `temp_converter_mcp_server.py` — MCP server with tools to convert between Celsius, Fahrenheit, and Kelvin

**Clients:**
- `weather_client_mcp.ipynb` — Jupyter notebook client for the weather server
- `temp_converter_client.ipynb` / `temp_converter_client.py` — Client for the temperature converter server

**Config:**
- `mcp.json` / `.vscode/mcp.json` — MCP server configuration

## Setup

Install dependencies:
```bash
pip install mcp fastmcp
```

Run a server:
```bash
python weather/weather_server.py
python weather/temp_converter_mcp_server.py
```

## Notes

- `.env` is excluded from version control — add your API keys there
