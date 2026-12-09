"""The shopfloor agent: a LangGraph loop of model -> tools -> model, using my MCP server."""

import asyncio
import os
import sys
import time

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_ollama import ChatOllama
from langfuse import get_client, propagate_attributes
from langfuse.langchain import CallbackHandler
from langgraph.graph import END, START, MessagesState, StateGraph
from mcp import Client

from shopfloor_agent.mcp_client import load_tools, run_tool, server_for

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
    # keep_alive="30m": keep the model in RAM for 30 min after the last request (default 5 min) to avoid cold starts.
    llm = ChatOllama(model=MODEL, reasoning=False, temperature=0, keep_alive="30m").bind_tools(tools)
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
            # One "tool" span per call, so each tool shows up with its own time, input and output.
            with get_client().start_as_current_observation(
                as_type="tool", name=call["name"], input=call["args"]
            ) as span:
                output = await run_tool(client, call["name"], call["args"])
                span.update(output=output)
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
    """Answer one question as one user, traced in Langfuse. Returns the answer, tools used and time taken."""
    langfuse = get_client()
    with langfuse.start_as_current_observation(as_type="agent", name="ask", input={"question": question}) as root:
        with propagate_attributes(user_id=username, tags=[role], trace_name="ask"):
            async with Client(server_for(username, role)) as client:
                agent = build_graph(client, await load_tools(client, role), username, role)
                start = time.perf_counter()
                result = await agent.ainvoke(
                    {"messages": [HumanMessage(question)]},
                    config={"recursion_limit": 10, "callbacks": [CallbackHandler()]},
                )
                seconds = time.perf_counter() - start

            messages = result["messages"]
            answer = {
                "answer": messages[-1].content,
                "tools_used": [m.name for m in messages if isinstance(m, ToolMessage)],
                "seconds": round(seconds, 1),
            }
            root.update(output=answer)
    return answer


def main() -> None:
    """Ask one question from the terminal (as a local operator) and send the trace to Langfuse."""
    question = " ".join(sys.argv[1:]) or "Is CNC-03 OK, and do we have the parts to repair it?"
    result = asyncio.run(run_agent(question))
    print(f"tools used: {result['tools_used']}  |  {result['seconds']} s\n{result['answer']}")
    get_client().flush()  # short-lived program: send the buffered trace before exiting


if __name__ == "__main__":
    main()
