"""Lesson 3.2: connect to my MCP server from Python, list its tools and call one."""

import asyncio
import sys

from mcp import Client, StdioServerParameters

# How to start my server: the same Python that runs this script, with my server module.
SERVER = StdioServerParameters(command=sys.executable, args=["-m", "shopfloor_agent.mcp_server"])


async def main() -> None:
    async with Client(SERVER) as client:  # starts the server + MCP handshake
        tools = await client.list_tools()
        print(f"Server offers {len(tools.tools)} tools:\n")
        for tool in tools.tools:
            first_line = (tool.description or "").strip().splitlines()[0]
            print(f"- {tool.name}: {first_line}")
            print(f"  inputs: {tool.input_schema}\n")

        result = await client.call_tool("get_machine_status", {"machine_id": "CNC-03"})
        print("is_error:   ", result.is_error)
        print("structured: ", result.structured_content)
        print("as text:    ", result.content[0].text)


asyncio.run(main())
