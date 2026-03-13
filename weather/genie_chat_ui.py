"""
Databricks Genie Chat UI
Streamlit app wrapping the GenieManagedMCPClient.

Run with:
    streamlit run genie_chat_ui.py
"""

import asyncio
import os

import streamlit as st
from anthropic import Anthropic
from databricks.sdk import WorkspaceClient
from databricks_mcp import DatabricksMCPClient
from dotenv import load_dotenv

load_dotenv(override=True)

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

DATABRICKS_HOST = os.getenv("DATABRICKS_HOST", "").rstrip("/")
GENIE_SPACE_ID  = os.getenv("GENIE_SPACE_ID", "")
MCP_SERVER_URL  = f"{DATABRICKS_HOST}/api/2.0/mcp/genie/{GENIE_SPACE_ID}"


# ---------------------------------------------------------------------------
# MCP Client (same logic as genie_managed_mcp_client.ipynb)
# ---------------------------------------------------------------------------

class GenieManagedMCPClient:
    def __init__(self, server_url: str, genie_space_id: str = ""):
        self.server_url     = server_url
        self.genie_space_id = genie_space_id
        self.anthropic      = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        self.workspace_client = WorkspaceClient(
            host=os.getenv("DATABRICKS_HOST"),
            token=os.getenv("DATABRICKS_TOKEN") or None,
            client_id=os.getenv("DATABRICKS_CLIENT_ID") or None,
            client_secret=os.getenv("DATABRICKS_CLIENT_SECRET") or None,
        )
        self.mcp = DatabricksMCPClient(
            server_url=self.server_url,
            workspace_client=self.workspace_client,
        )

    async def list_tools(self) -> list[dict]:
        tools = await self.mcp.alist_tools()
        return [
            {
                "name": t.name,
                "description": t.description or "",
                "input_schema": t.inputSchema,
            }
            for t in tools
        ]

    async def call_tool(self, name: str, args: dict):
        return await self.mcp.acall_tool(name, args)

    async def chat(self, user_query: str) -> tuple[str, list[str]]:
        """
        Returns (final_answer, tool_call_log) so the UI can show
        what happened under the hood.
        """
        tools    = await self.list_tools()
        tool_log = []

        space_hint = (
            f"The Genie space ID to use is: {self.genie_space_id}.\n"
            if self.genie_space_id else ""
        )
        system = (
            "You are a helpful data analyst assistant with access to Databricks Genie.\n"
            + space_hint +
            "Use the Genie tools to answer the user's question about their data.\n"
            "Typical tool call order:\n"
            "  1. start_conversation  — begin a conversation with the user's question.\n"
            "  2. poll_message_until_complete — wait for Genie to finish.\n"
            "  3. get_message_attachment_query_result — retrieve the data rows.\n"
            "Summarise the results clearly and concisely."
        )

        messages = [{"role": "user", "content": user_query}]

        for _ in range(10):
            response = self.anthropic.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=4096,
                system=system,
                messages=messages,
                tools=tools,
            )

            messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason == "end_turn":
                answer = "\n".join(
                    block.text
                    for block in response.content
                    if hasattr(block, "text") and block.text.strip()
                )
                return answer, tool_log

            if response.stop_reason == "tool_use":
                tool_results = []
                for block in response.content:
                    if block.type != "tool_use":
                        continue

                    tool_log.append(f"**{block.name}** `{block.input}`")
                    mcp_result = await self.call_tool(block.name, block.input)

                    if mcp_result.isError:
                        result_text = f"Error: {mcp_result.content}"
                    elif mcp_result.content:
                        result_text = mcp_result.content[0].text
                    else:
                        result_text = "(no content returned)"

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": [{"type": "text", "text": result_text}],
                    })

                messages.append({"role": "user", "content": tool_results})  # type: ignore[arg-type]
                continue

            break

        return "Max iterations reached without a final answer.", tool_log


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def get_client() -> GenieManagedMCPClient:
    """Return a cached client stored in session state."""
    if "genie_client" not in st.session_state:
        st.session_state.genie_client = GenieManagedMCPClient(
            server_url=MCP_SERVER_URL,
            genie_space_id=GENIE_SPACE_ID,
        )
    return st.session_state.genie_client


def run_async(coro):
    """Run an async coroutine from synchronous Streamlit code."""
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Databricks Genie Chat",
    page_icon="🔷",
    layout="centered",
)

# ── Header ──────────────────────────────────────────────────────────────────
st.title("🔷 Databricks Genie Chat")

with st.expander("Connection info", expanded=False):
    host_display = DATABRICKS_HOST or "*(not set — check .env)*"
    space_display = GENIE_SPACE_ID or "*(not set — check .env)*"
    st.markdown(f"""
| Setting | Value |
|---|---|
| Databricks host | `{host_display}` |
| Genie space ID | `{space_display}` |
| MCP endpoint | `{MCP_SERVER_URL}` |
| Model | `claude-sonnet-4-6` |
""")

# Warn if not configured
if not DATABRICKS_HOST or not GENIE_SPACE_ID:
    st.error(
        "Missing config. Set `DATABRICKS_HOST`, `GENIE_SPACE_ID`, and "
        "`DATABRICKS_TOKEN` in your `.env` file, then restart."
    )
    st.stop()

# ── Chat history ─────────────────────────────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("tool_log"):
            with st.expander("Tool calls", expanded=False):
                for entry in msg["tool_log"]:
                    st.markdown(f"- {entry}")

# ── Input ────────────────────────────────────────────────────────────────────
if prompt := st.chat_input("Ask anything about your data…"):
    # Show user message immediately
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Call Genie and stream back the answer
    with st.chat_message("assistant"):
        with st.spinner("Querying Genie…"):
            client = get_client()
            answer, tool_log = run_async(client.chat(prompt))

        st.markdown(answer)
        if tool_log:
            with st.expander("Tool calls", expanded=False):
                for entry in tool_log:
                    st.markdown(f"- {entry}")

    st.session_state.messages.append({
        "role": "assistant",
        "content": answer,
        "tool_log": tool_log,
    })

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("Options")
    if st.button("Clear chat history"):
        st.session_state.messages = []
        st.rerun()

    st.divider()
    st.caption("Powered by Databricks Genie + Claude claude-sonnet-4-6")
