"""Web API for the shopfloor agent."""

from datetime import datetime
from typing import Annotated, Literal

import jwt
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from langgraph.errors import GraphRecursionError
from pydantic import BaseModel, Field

from shopfloor_agent.agent import run_agent
from shopfloor_agent.db import get_connection
from shopfloor_agent.mcp_server import list_machines
from shopfloor_agent.security import authenticate, create_access_token, decode_access_token

app = FastAPI(
    title="Shopfloor Agent API",
    version="0.1.0",
    description="Self-hosted maintenance assistant for the fictional factory Werk Nord.",
)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")  # reads "Authorization: Bearer <token>"


class User(BaseModel):
    username: str
    role: str


def get_current_user(token: Annotated[str, Depends(oauth2_scheme)]) -> User:
    """The guard: check the token and return who is asking, or answer 401."""
    try:
        payload = decode_access_token(token)
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401, detail="Invalid or expired token.", headers={"WWW-Authenticate": "Bearer"}
        ) from None
    return User(username=payload["sub"], role=payload["role"])


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_technician(user: CurrentUser) -> User:
    """Second guard: logged in AND technician, otherwise 403."""
    if user.role != "technician":
        raise HTTPException(status_code=403, detail="Only technicians may read the audit log.")
    return user


class Health(BaseModel):
    status: str


class Machine(BaseModel):
    id: str
    name: str
    machine_type: str
    line: str
    status: str
    is_running: bool


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500, examples=["Is CNC-03 OK?"])


class AskResponse(BaseModel):
    answer: str
    tools_used: list[str]
    seconds: float


class Token(BaseModel):
    access_token: str
    token_type: str


class AuditEntry(BaseModel):
    id: int
    username: str
    role: str
    tool: str
    arguments: dict
    outcome: str
    created_at: datetime


@app.get("/health", response_model=Health)
def health() -> dict:
    """Check that the API is running."""
    return {"status": "ok"}


@app.post("/token", response_model=Token)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()]) -> dict:
    """Log in with username and password. Returns a JWT that is valid for 30 minutes."""
    user = authenticate(form.username, form.password)
    if user is None:
        raise HTTPException(
            status_code=401, detail="Wrong username or password.", headers={"WWW-Authenticate": "Bearer"}
        )
    return {"access_token": create_access_token(user["username"], user["role"]), "token_type": "bearer"}


@app.get("/me", response_model=User)
def me(user: CurrentUser) -> User:
    """Show who you are logged in as."""
    return user


@app.get("/machines", response_model=list[Machine])
def get_machines(
    user: CurrentUser, status: Literal["running", "warning", "down", "maintenance"] | None = None
) -> list[dict]:
    """List all machines, optionally filtered by status. Plain database query, no AI involved."""
    return list_machines(status)


@app.post("/ask", response_model=AskResponse)
async def ask(request: AskRequest, user: CurrentUser) -> dict:
    """Ask the maintenance agent a question in plain language (takes about 20-80 s on CPU)."""
    try:
        return await run_agent(request.question, user.username, user.role)
    except GraphRecursionError as exc:
        raise HTTPException(status_code=504, detail="The agent needed too many steps and was stopped.") from exc


@app.get("/audit", response_model=list[AuditEntry])
def read_audit(
    user: Annotated[User, Depends(require_technician)], limit: Annotated[int, Query(ge=1, le=200)] = 20
) -> list[dict]:
    """Newest audit log entries first (technicians only)."""
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, username, role, tool, arguments, outcome, created_at FROM audit_log ORDER BY id DESC LIMIT %s",
            (limit,),
        ).fetchall()
