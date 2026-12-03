"""Lesson 3.3: one full agent loop by hand: question -> tool call -> MCP -> answer."""

import asyncio
import os
import time

import ollama
from dotenv import load_dotenv
from mcp import Client

from shopfloor_agent.mcp_client import SERVER, load_tools, run_tool

load_dotenv()
MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5:4b")
QUESTION = "Do we have spare parts in stock to repair CNC-03?"


async def main() -> None:
    async with Client(SERVER) as client:
        tools = await load_tools(client)
        messages = [{"role": "user", "content": QUESTION}]

        # 1) The model reads the question and the 4 tool schemas, then asks for tools.
        start = time.perf_counter()
        response = ollama.chat(model=MODEL, messages=messages, tools=tools, think=False)
        print(f"1) model ({time.perf_counter() - start:.1f} s) asks for: {response.message.tool_calls}\n")
        messages.append(response.message)

        # 2) My code runs each requested tool on the MCP server and gives the result back.
        for call in response.message.tool_calls or []:
            output = await run_tool(client, call.function.name, dict(call.function.arguments))
            print(f"2) tool {call.function.name} returned:\n{output}\n")
            messages.append({"role": "tool", "tool_name": call.function.name, "content": output})

        # 3) The model reads the tool results and writes the final answer.
        start = time.perf_counter()
        final = ollama.chat(model=MODEL, messages=messages, tools=tools, think=False)
        print(f"3) final answer ({time.perf_counter() - start:.1f} s):\n{final.message.content}")


asyncio.run(main())
