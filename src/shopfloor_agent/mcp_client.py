"""My own bridge between MCP (v2) and the LLM: tool schemas out, tool calls in.

Why my own? langchain-mcp-adapters 0.3.2 requires mcp<2.0, but my server uses mcp 2.3.
"""

import os
import sys

from mcp import Client, StdioServerParameters

# Which tools each role may see. Operators only read; technicians may also create tickets.
READ_TOOLS = {"list_machines", "get_machine_status", "list_open_tickets", "check_spare_part"}
ROLE_TOOLS = {
    "operator": READ_TOOLS,
    "technician": READ_TOOLS | {"create_ticket"},
}


def server_for(username: str, role: str) -> StdioServerParameters:
    """How to start my MCP server for one user: the identity goes in as environment variables."""
    env = {**os.environ, "SHOPFLOOR_USER": username, "SHOPFLOOR_ROLE": role}
    return StdioServerParameters(command=sys.executable, args=["-m", "shopfloor_agent.mcp_server"], env=env)


# Default for local scripts: least privilege (operator).
SERVER = server_for("local_dev", "operator")


def mcp_tool_to_llm_tool(tool) -> dict:
    """Convert one MCP tool into the function-calling format that Ollama and LangChain understand."""
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": (tool.description or "").strip(),
            "parameters": tool.input_schema,
        },
    }


async def load_tools(client: Client, role: str = "operator") -> list[dict]:
    """Ask the MCP server for its tools and keep only the ones this role may use."""
    allowed = ROLE_TOOLS.get(role, set())  # unknown role -> no tools at all
    result = await client.list_tools()
    return [mcp_tool_to_llm_tool(tool) for tool in result.tools if tool.name in allowed]


async def run_tool(client: Client, name: str, arguments: dict) -> str:
    """Run a tool on the MCP server and return its result as text for the model."""
    try:
        result = await client.call_tool(name, arguments)
    except Exception as exc:  # unknown tool name, bad arguments, server problem
        return f"Tool error: {exc}"

    text = "\n".join(block.text for block in result.content if getattr(block, "text", None))
    return f"Tool error: {text}" if result.is_error else text
