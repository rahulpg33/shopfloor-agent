"""MCP server exposing factory tools for the shopfloor agent."""

from mcp.server import MCPServer

from shopfloor_agent.db import get_connection

mcp = MCPServer("shopfloor")


@mcp.tool()
def get_machine_status(machine_id: str) -> dict:
    """Get the current status of one machine.

    Use this when the user asks how a machine is doing, whether it is running,
    or about its operating hours or last maintenance date.

    Args:
        machine_id: The machine ID, for example "CNC-03" or "WLD-01".
    """
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, name, machine_type, line, status, operating_hours, last_maintenance "
            "FROM machines WHERE id = %s",
            (machine_id.strip().upper(),),
        ).fetchone()

    if row is None:
        return {"error": f"No machine with ID '{machine_id}'. Example IDs: CNC-03, WLD-01."}

    row["last_maintenance"] = row["last_maintenance"].isoformat() if row["last_maintenance"] else None
    return row


def main() -> None:
    """Start the MCP server (it talks over stdin/stdout)."""
    mcp.run()


if __name__ == "__main__":
    main()