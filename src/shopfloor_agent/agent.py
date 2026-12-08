"""The shopfloor agent: a LangGraph loop of model -> tools -> model, using my MCP server."""

import asyncio
import os
import sys
import time

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_ollama import ChatOllama
from langgraph.graph import END, START, MessagesState, StateGraph
from mcp import Client

from shopfloor_agent.mcp_client import SERVER, load_tools, run_tool, server_for

load_dotenv()
MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5:4b")

SYSTEM_PROMPT = """You are the maintenance assistant of the factory "Werk Nord". You help operators and technicians.
Rules:
1. Only state facts that come from tool results. Never guess machine IDs, numbers or dates.
2. Copy numbers, IDs and dates exactly as the tools return them.
3. For questions about several machines, a line or the whole factory, call list_machines first.
4. When a machine has status warning or down, also call list_open_tickets for that machine.
5. If the tools cannot answer the question, say so clearly.
6. Only call create_ticket when the user explicitly asks to create or open a ticket.
7. Keep answers short: at most 5 sentences or bullet points."""


def build_graph(client: Client, tools: list[dict], username: str = "local_dev", role: str = "operator"):
    """Build the agent graph: model -> (tools -> model)* -> END, for one user."""
    llm = ChatOllama(model=MODEL, reasoning=False, temperature=0).bind_tools(tools)
    user_note = (
        f"\nThe current user is '{username}' with the role '{role}'. "
        "Operators can only read information and cannot create tickets. "
        "If an operator asks you to create a ticket, say that their role does not allow it "
        "and that a technician can create it."
    )

    async def call_model(state: MessagesState) -> dict:
        response = await llm.ainvoke([SystemMessage(SYSTEM_PROMPT + user_note)] + state["messages"])
        return {"messages": [response]}

    async def call_tools(state: MessagesState) -> dict:
        last = state["messages"][-1]
        results = []
        for call in last.tool_calls:
            output = await run_tool(client, call["name"], call["args"])
            results.append(ToolMessage(content=output, tool_call_id=call["id"], name=call["name"]))
        return {"messages": results}

    def should_continue(state: MessagesState) -> str:
        return "tools" if state["messages"][-1].tool_calls else END

    graph = StateGraph(MessagesState)
    graph.add_node("model", call_model)
    graph.add_node("tools", call_tools)
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", should_continue, ["tools", END])
    graph.add_edge("tools", "model")
    return graph.compile()


async def run_agent(question: str, username: str = "local_dev", role: str = "operator") -> dict:
    """Answer one question as one user. Returns the answer, the tools used and the time taken."""
    async with Client(server_for(username, role)) as client:
        agent = build_graph(client, await load_tools(client, role), username, role)
        start = time.perf_counter()
        result = await agent.ainvoke({"messages": [HumanMessage(question)]}, config={"recursion_limit": 10})
        seconds = time.perf_counter() - start

    messages = result["messages"]
    return {
        "answer": messages[-1].content,
        "tools_used": [m.name for m in messages if isinstance(m, ToolMessage)],
        "seconds": round(seconds, 1),
    }


async def ask(question: str) -> None:
    """Run one question through the agent and print every step with its time."""
    async with Client(SERVER) as client:
        tools = await load_tools(client)
        agent = build_graph(client, tools)
        start = time.perf_counter()
        async for update in agent.astream(
            {"messages": [HumanMessage(question)]},
            config={"recursion_limit": 10},  # safety stop: max 10 steps
            stream_mode="updates",
        ):
            for node, data in update.items():
                elapsed = time.perf_counter() - start
                for msg in data["messages"]:
                    if node == "tools":
                        print(f"[{elapsed:5.1f} s] tool {msg.name} returned {len(msg.content)} characters")
                    elif msg.tool_calls:
                        calls = [(c["name"], c["args"]) for c in msg.tool_calls]
                        print(f"[{elapsed:5.1f} s] model asks for: {calls}")
                    else:
                        print(f"[{elapsed:5.1f} s] final answer:\n{msg.content}")


def main() -> None:
    question = " ".join(sys.argv[1:]) or "Is CNC-03 OK, and do we have the parts to repair it?"
    asyncio.run(ask(question))


if __name__ == "__main__":
    main()
