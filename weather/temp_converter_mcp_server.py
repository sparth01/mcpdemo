from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Temperature Converter")


@mcp.tool()
def celsius_to_fahrenheit(celsius: float) -> float:
    """Convert temperature from Celsius to Fahrenheit."""
    return (celsius * 9 / 5) + 32


@mcp.tool()
def fahrenheit_to_celsius(fahrenheit: float) -> float:
    """Convert temperature from Fahrenheit to Celsius."""
    return (fahrenheit - 32) * 5 / 9


@mcp.tool()
def celsius_to_kelvin(celsius: float) -> float:
    """Convert temperature from Celsius to Kelvin."""
    return celsius + 273.15


@mcp.tool()
def kelvin_to_celsius(kelvin: float) -> float:
    """Convert temperature from Kelvin to Celsius."""
    return kelvin - 273.15


@mcp.tool()
def fahrenheit_to_kelvin(fahrenheit: float) -> float:
    """Convert temperature from Fahrenheit to Kelvin."""
    return (fahrenheit - 32) * 5 / 9 + 273.15


@mcp.tool()
def kelvin_to_fahrenheit(kelvin: float) -> float:
    """Convert temperature from Kelvin to Fahrenheit."""
    return (kelvin - 273.15) * 9 / 5 + 32


if __name__ == "__main__":
    mcp.run()
