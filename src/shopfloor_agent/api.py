"""Web API for the shopfloor agent."""

from typing import Literal

from fastapi import FastAPI, HTTPException
from langgraph.errors import GraphRecursionError
from pydantic import BaseModel, Field

from shopfloor_agent.agent import run_agent
from shopfloor_agent.mcp_server import list_machines

app = FastAPI(
    title="Shopfloor Agent API",
    version="0.1.0",
    description="Self-hosted maintenance assistant for the fictional factory Werk Nord.",
)


class Health(BaseModel):
    status: str


class Machine(BaseModel):
    id: str
    name: str
    machine_type: str
    line: str
    status: str


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500, examples=["Is CNC-03 OK?"])


class AskResponse(BaseModel):
    answer: str
    tools_used: list[str]
    seconds: float


@app.get("/health", response_model=Health)
def health() -> dict:
    """Check that the API is running."""
    return {"status": "ok"}


@app.get("/machines", response_model=list[Machine])
def get_machines(status: Literal["running", "warning", "down", "maintenance"] | None = None) -> list[dict]:
    """List all machines, optionally filtered by status. Plain database query, no AI involved."""
    return list_machines(status)


@app.post("/ask", response_model=AskResponse)
async def ask(request: AskRequest) -> dict:
    """Ask the maintenance agent a question in plain language (takes about 20-80 s on CPU)."""
    try:
        return await run_agent(request.question)
    except GraphRecursionError as exc:
        raise HTTPException(status_code=504, detail="The agent needed too many steps and was stopped.") from exc
