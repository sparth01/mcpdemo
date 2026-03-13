"""
get_employee_email.py
Look up an employee's email address by employee ID via Databricks Genie MCP.

Usage:
    python get_employee_email.py <employee_id>
    python get_employee_email.py          # prompts for ID interactively
"""

import asyncio
import os
import sys

from anthropic import Anthropic
from databricks.sdk import WorkspaceClient
from databricks_mcp import DatabricksMCPClient
from dotenv import load_dotenv

load_dotenv(override=True)

DATABRICKS_HOST = os.getenv("DATABRICKS_HOST", "").rstrip("/")
GENIE_SPACE_ID  = os.getenv("GENIE_SPACE_ID", "")
MCP_SERVER_URL  = f"{DATABRICKS_HOST}/api/2.0/mcp/genie/{GENIE_SPACE_ID}"


# ---------------------------------------------------------------------------
# MCP client (mirrors genie_managed_mcp_client.ipynb)
# ---------------------------------------------------------------------------

class GenieManagedMCPClient:
    def __init__(self):
        self.anthropic = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        self.workspace_client = WorkspaceClient(
            host=os.getenv("DATABRICKS_HOST"),
            token=os.getenv("DATABRICKS_TOKEN") or None,
            client_id=os.getenv("DATABRICKS_CLIENT_ID") or None,
            client_secret=os.getenv("DATABRICKS_CLIENT_SECRET") or None,
        )
        self.mcp = DatabricksMCPClient(
            server_url=MCP_SERVER_URL,
            workspace_client=self.workspace_client,
        )

    async def _list_tools(self) -> list[dict]:
        tools = await self.mcp.alist_tools()
        return [
            {
                "name": t.name,
                "description": t.description or "",
                "input_schema": t.inputSchema,
            }
            for t in tools
        ]

    async def _call_tool(self, name: str, args: dict):
        return await self.mcp.acall_tool(name, args)

    async def ask(self, question: str) -> str:
        """Run an agentic loop and return Claude's final text answer."""
        tools    = await self._list_tools()
        messages = [{"role": "user", "content": question}]
        system = (
            f"You are a data assistant. The Genie space ID is: {GENIE_SPACE_ID}.\n"
            "Use the Genie tools to answer the user's question precisely.\n"
            "Return only the specific value requested — no extra commentary."
        )

        for _ in range(10):
            response = self.anthropic.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=1024,
                system=system,
                messages=messages,
                tools=tools,
            )

            messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason == "end_turn":
                return "\n".join(
                    b.text for b in response.content
                    if hasattr(b, "text") and b.text.strip()
                )

            if response.stop_reason == "tool_use":
                tool_results = []
                for block in response.content:
                    if block.type != "tool_use":
                        continue
                    result = await self._call_tool(block.name, block.input)
                    text = (
                        result.content[0].text
                        if result.content and not result.isError
                        else f"Error: {result.content}"
                    )
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": [{"type": "text", "text": text}],
                    })
                messages.append({"role": "user", "content": tool_results})  # type: ignore[arg-type]
                continue

            break

        return "Could not retrieve an answer."


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

async def get_email(employee_id: str) -> str:
    client   = GenieManagedMCPClient()
    question = f"What is the email address of the employee with ID {employee_id}?"
    return await client.ask(question)


def main():
    if len(sys.argv) > 1:
        employee_id = sys.argv[1].strip()
    else:
        employee_id = input("Enter employee ID: ").strip()

    if not employee_id:
        print("Error: employee ID cannot be empty.")
        sys.exit(1)

    if not DATABRICKS_HOST or not GENIE_SPACE_ID:
        print("Error: DATABRICKS_HOST and GENIE_SPACE_ID must be set in .env")
        sys.exit(1)

    print(f"Looking up email for employee ID: {employee_id} ...")
    email = asyncio.run(get_email(employee_id))
    print(f"Email: {email}")


if __name__ == "__main__":
    main()
