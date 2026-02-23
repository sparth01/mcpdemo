import asyncio
import os
from contextlib import AsyncExitStack
from typing import Optional

from anthropic import Anthropic
from dotenv import load_dotenv
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

load_dotenv(override=True)

SERVER_SCRIPT = "/Users/sparth01/claudecode/weather/temp_converter_mcp_server.py"
PYTHON = "/opt/anaconda3/bin/python"


class TempConverterMCPClient:
    def __init__(self):
        self.session: Optional[ClientSession] = None
        self.exit_stack = AsyncExitStack()
        self.anthropic = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

    async def connect(self):
        params = StdioServerParameters(
            command=PYTHON,
            args=[SERVER_SCRIPT],
        )
        transport = await self.exit_stack.enter_async_context(stdio_client(params))
        stdin, stdout = transport
        self.session = await self.exit_stack.enter_async_context(
            ClientSession(stdin, stdout)
        )
        await self.session.initialize()
        print("Connected to temp-converter MCP server.")

    async def close(self):
        await self.exit_stack.aclose()

    async def list_tools(self):
        resp = await self.session.list_tools()
        return [
            {
                "name": t.name,
                "description": t.description or "",
                "input_schema": t.inputSchema,
            }
            for t in resp.tools
        ]

    async def call_tool(self, name: str, args: dict):
        return await self.session.call_tool(name, args)

    async def chat(self, user_query: str) -> str:
        if self.session is None:
            raise RuntimeError("Not connected — call connect() first.")

        tools = await self.list_tools()
        messages = [{"role": "user", "content": user_query}]

        # First call: let Claude decide which tool(s) to use
        response = self.anthropic.messages.create(
            model="claude-opus-4-6",
            max_tokens=1024,
            messages=messages,
            tools=tools,
        )

        # If Claude didn't call any tools, return its text directly
        if response.stop_reason != "tool_use":
            return "".join(
                c.text for c in response.content if hasattr(c, "text")
            )

        # Execute every tool Claude requested
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                mcp_result = await self.call_tool(block.name, block.input)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": [{"type": "text", "text": str(mcp_result.content[0].text)}],
                })

        # Second call: give Claude the tool results so it can answer naturally
        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": tool_results})

        final = self.anthropic.messages.create(
            model="claude-opus-4-6",
            max_tokens=1024,
            messages=messages,
            tools=tools,
        )

        return "".join(c.text for c in final.content if hasattr(c, "text"))


async def main():
    client = TempConverterMCPClient()
    await client.connect()

    # Show available tools
    tools = await client.list_tools()
    print("\nAvailable tools:")
    for t in tools:
        print(f"  • {t['name']}: {t['description']}")

    # Demo queries
    queries = [
        "Convert 100 degrees Celsius to Fahrenheit.",
        "What is 32°F in Celsius and Kelvin?",
        "Convert 300 Kelvin to Celsius and Fahrenheit.",
    ]

    print()
    for query in queries:
        print(f"User: {query}")
        answer = await client.chat(query)
        print(f"Assistant: {answer}\n")

    await client.close()


if __name__ == "__main__":
    asyncio.run(main())
