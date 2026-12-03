"""Lesson 3.5: ask the agent 5 questions and measure where the time goes."""

import asyncio
import time

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.errors import GraphRecursionError
from mcp import Client

from shopfloor_agent.agent import build_graph
from shopfloor_agent.mcp_client import SERVER, load_tools

QUESTIONS = [
    "What should the maintenance team work on first?",
    "Do we have an air filter for the compressor CMP-01?",
    "What is the status of machine CNC-99?",
    "Which machines are not running right now?",
    "Open a high priority ticket for WLD-01: welding wire feeder jams.",
]
NS = 1_000_000_000  # Ollama reports durations in nanoseconds


async def main() -> None:
    async with Client(SERVER) as client:
        agent = build_graph(client, await load_tools(client))

        for number, question in enumerate(QUESTIONS, start=1):
            print(f"\n=== Q{number}: {question}")
            start = time.perf_counter()
            try:
                result = await agent.ainvoke({"messages": [HumanMessage(question)]}, config={"recursion_limit": 10})
            except GraphRecursionError:
                print(f"STOPPED by recursion limit after {time.perf_counter() - start:.1f} s")
                continue
            total = time.perf_counter() - start

            messages = result["messages"]
            tools_used = [(m.name) for m in messages if isinstance(m, ToolMessage)]
            model_calls = [m for m in messages if isinstance(m, AIMessage)]

            def total_of(key: str, calls: list = model_calls) -> float:
                return sum(m.response_metadata.get(key, 0) or 0 for m in calls)

            reading = total_of("prompt_eval_duration") / NS
            writing = total_of("eval_duration") / NS
            loading = total_of("load_duration") / NS
            tokens_in = int(total_of("prompt_eval_count"))
            tokens_out = int(total_of("eval_count"))

            print(f"tools used: {tools_used or 'none'}")
            print(f"answer: {messages[-1].content}")
            print(
                f"time: {total:.1f} s total | {len(model_calls)} model calls | "
                f"reading {reading:.1f} s ({tokens_in} tokens) | writing {writing:.1f} s ({tokens_out} tokens) | "
                f"loading {loading:.1f} s"
            )


asyncio.run(main())
