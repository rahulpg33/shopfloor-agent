"""MCP server exposing factory tools for the shopfloor agent."""

import functools
import inspect
import os
from typing import Literal

from mcp.server import MCPServer
from psycopg.types.json import Jsonb

from shopfloor_agent.db import get_connection


def current_user() -> tuple[str, str]:
    """Who is using this server process (set by the API). If nobody is set: least privilege."""
    return os.environ.get("SHOPFLOOR_USER", "anonymous"), os.environ.get("SHOPFLOOR_ROLE", "operator")


def write_audit(tool: str, arguments: dict, outcome: str) -> None:
    """Write one row to audit_log: who called which tool with which inputs, and how it ended."""
    username, role = current_user()
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO audit_log (username, role, tool, arguments, outcome) VALUES (%s, %s, %s, %s, %s)",
            (username, role, tool, Jsonb(arguments), outcome),
        )


def audited(func):
    """Decorator: write an audit_log row for every call of a tool (ok / error / denied)."""
    signature = inspect.signature(func)

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        arguments = dict(signature.bind(*args, **kwargs).arguments)  # {"machine_id": "CNC-03", ...}
        try:
            result = func(*args, **kwargs)
        except Exception:
            write_audit(func.__name__, arguments, "error")
            raise
        outcome = "ok"
        if isinstance(result, dict) and "error" in result:
            outcome = "denied" if result["error"].startswith("Permission denied") else "error"
        write_audit(func.__name__, arguments, outcome)
        return result

    return wrapper


mcp = MCPServer("shopfloor")


@mcp.tool()
@audited
def list_machines(
    status: Literal["running", "warning", "down", "maintenance"] | None = None,
) -> list[dict]:
    """List all machines in the factory with their line and status, optionally only one status.

    Use this for questions about several machines, a production line or the whole factory,
    for example "which machines are down?". Status meanings:
    running = normal operation; warning = still running but with a problem;
    down = stopped because of a fault; maintenance = stopped for planned service.
    Each machine also has is_running (true for running and warning, false for down and maintenance).

    Args:
        status: Optional filter, one of "running", "warning", "down", "maintenance".
    """
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, name, machine_type, line, status, status IN ('running', 'warning') AS is_running "
            "FROM machines WHERE (%(status)s::text IS NULL OR status = %(status)s) ORDER BY id",
            {"status": status},
        ).fetchall()


@mcp.tool()
@audited
def get_machine_status(machine_id: str) -> dict:
    """Get the current status of one machine.

    Use this when the user asks how a machine is doing, whether it is running,
    or about its operating hours or last maintenance date. The result also lists the
    machine's open tickets, so mention them when the machine has a problem.

    Args:
        machine_id: The machine ID, for example "CNC-03" or "WLD-01".
    """
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, name, machine_type, line, status, status IN ('running', 'warning') AS is_running, "
            "operating_hours, last_maintenance "
            "FROM machines WHERE id = %s",
            (machine_id.strip().upper(),),
        ).fetchone()
        open_tickets = conn.execute(
            "SELECT id, title, priority, status FROM tickets WHERE machine_id = %s AND status <> 'closed' ORDER BY id",
            (machine_id.strip().upper(),),
        ).fetchall()

    if row is None:
        return {"error": f"No machine with ID '{machine_id}'. Example IDs: CNC-03, WLD-01."}

    row["last_maintenance"] = row["last_maintenance"].isoformat() if row["last_maintenance"] else None
    row["open_tickets"] = open_tickets
    return row


@mcp.tool()
@audited
def list_open_tickets(machine_id: str | None = None) -> list[dict]:
    """List maintenance tickets that are not closed, most urgent first.

    Use this when the user asks about open problems, pending repairs or what to work on next.
    Leave machine_id empty to get open tickets for all machines.

    Args:
        machine_id: Optional machine ID, for example "WLD-01", to show only that machine's tickets.
    """
    sql = """
        SELECT t.id, t.machine_id, m.name AS machine_name, m.line,
               t.title, t.priority, t.status, t.created_by, t.created_at
        FROM tickets t
        JOIN machines m ON m.id = t.machine_id
        WHERE t.status <> 'closed'
          AND (%(machine_id)s::text IS NULL OR t.machine_id = %(machine_id)s)
        ORDER BY CASE t.priority WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END,
                 t.created_at
    """
    cleaned = machine_id.strip().upper() if machine_id else None
    with get_connection() as conn:
        rows = conn.execute(sql, {"machine_id": cleaned}).fetchall()

    for row in rows:
        row["created_at"] = row["created_at"].isoformat()
    return rows


@mcp.tool()
@audited
def check_spare_part(machine_id: str) -> dict:
    """Check which spare parts fit a machine and whether they are in stock.

    Use this before suggesting a repair, to see if the needed parts are available and where they are stored.

    Args:
        machine_id: The machine ID, for example "CNC-03".
    """
    cleaned = machine_id.strip().upper()
    with get_connection() as conn:
        machine = conn.execute("SELECT id, name, machine_type FROM machines WHERE id = %s", (cleaned,)).fetchone()
        if machine is None:
            return {"error": f"No machine with ID '{machine_id}'. Example IDs: CNC-03, WLD-01."}

        parts = conn.execute(
            "SELECT id, name, quantity, location, quantity > 0 AS in_stock "
            "FROM spare_parts WHERE machine_type = %s ORDER BY id",
            (machine["machine_type"],),
        ).fetchall()

    return {"machine": machine, "parts": parts}


@mcp.tool()
@audited
def create_ticket(machine_id: str, title: str, priority: Literal["low", "medium", "high"]) -> dict:
    """Create a new maintenance ticket for a machine.

    Use this only when the user clearly asks to report a problem or open a ticket.
    If you are unsure about the machine ID, check it first with get_machine_status.

    Args:
        machine_id: The machine ID, for example "CNC-03".
        title: Short description of the problem, 5 to 200 characters.
        priority: "low", "medium" or "high".
    """
    username, role = current_user()
    if role != "technician":
        return {"error": "Permission denied: only technicians may create tickets."}

    cleaned_id = machine_id.strip().upper()
    cleaned_title = title.strip()
    cleaned_priority = priority.strip().lower()

    if cleaned_priority not in ("low", "medium", "high"):
        return {"error": "priority must be 'low', 'medium' or 'high'."}
    if not 5 <= len(cleaned_title) <= 200:
        return {"error": "title must be 5 to 200 characters long."}

    with get_connection() as conn:
        machine = conn.execute("SELECT id FROM machines WHERE id = %s", (cleaned_id,)).fetchone()
        if machine is None:
            return {"error": f"No machine with ID '{machine_id}'. Example IDs: CNC-03, WLD-01."}

        ticket = conn.execute(
            "INSERT INTO tickets (machine_id, title, priority, created_by) "
            "VALUES (%s, %s, %s, %s) "
            "RETURNING id, machine_id, title, priority, status, created_by, created_at",
            (cleaned_id, cleaned_title, cleaned_priority, username),
        ).fetchone()

    ticket["created_at"] = ticket["created_at"].isoformat()
    return {"created": ticket}


def main() -> None:
    """Start the MCP server (it talks over stdin/stdout)."""
    mcp.run()


if __name__ == "__main__":
    main()
