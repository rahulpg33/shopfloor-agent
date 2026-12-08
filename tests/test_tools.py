"""Tests for the MCP tools, run against the real (dev) database. Needs Docker running."""

import pytest

from shopfloor_agent.db import get_connection
from shopfloor_agent.mcp_server import (
    check_spare_part,
    create_ticket,
    get_machine_status,
    list_machines,
    list_open_tickets,
)


def test_get_machine_status_known_machine():
    result = get_machine_status("CNC-03")
    assert result["status"] == "warning"
    assert result["operating_hours"] == 11840


def test_get_machine_status_cleans_input():
    assert get_machine_status("  cnc-03 ")["id"] == "CNC-03"


def test_get_machine_status_unknown_machine_returns_error():
    assert "error" in get_machine_status("XYZ-99")


def test_list_machines_all():
    assert len(list_machines()) == 6


def test_list_machines_filter_by_status():
    assert [m["id"] for m in list_machines("down")] == ["WLD-01"]


def test_open_tickets_most_urgent_first():
    tickets = list_open_tickets()
    rank = {"high": 1, "medium": 2, "low": 3}
    ranks = [rank[t["priority"]] for t in tickets]
    assert ranks == sorted(ranks)
    assert all(t["status"] != "closed" for t in tickets)


def test_check_spare_part_stock_flags():
    parts = {p["id"]: p for p in check_spare_part("CNC-03")["parts"]}
    assert parts["P-1042"]["in_stock"] is True
    assert parts["P-1043"]["in_stock"] is False


@pytest.fixture
def cleanup_tickets():
    """Collect IDs of tickets a test creates, and delete them after the test."""
    created = []
    yield created  # the test runs here
    with get_connection() as conn:
        for ticket_id in created:
            conn.execute("DELETE FROM tickets WHERE id = %s", (ticket_id,))


@pytest.fixture
def as_technician(monkeypatch):
    """Pretend the MCP server was started for technician 'test_tech'."""
    monkeypatch.setenv("SHOPFLOOR_USER", "test_tech")
    monkeypatch.setenv("SHOPFLOOR_ROLE", "technician")


def test_create_ticket_success(cleanup_tickets, as_technician):
    ticket = create_ticket("cnv-04", "  Test: belt noise  ", "Low")["created"]
    cleanup_tickets.append(ticket["id"])
    assert ticket["machine_id"] == "CNV-04"
    assert ticket["title"] == "Test: belt noise"
    assert ticket["priority"] == "low"
    assert ticket["status"] == "open"
    assert ticket["created_by"] == "test_tech"


@pytest.mark.parametrize(
    ("machine_id", "title", "priority", "expected_text"),
    [
        ("CNC-01", "Coolant low", "urgent", "priority"),
        ("CNC-01", "bad", "low", "title"),
        ("XYZ-99", "Valid title", "low", "No machine"),
    ],
)
def test_create_ticket_rejects_invalid_input(machine_id, title, priority, expected_text, as_technician):
    result = create_ticket(machine_id, title, priority)
    assert "error" in result
    assert expected_text in result["error"]


def test_create_ticket_denied_for_operator(monkeypatch):
    monkeypatch.setenv("SHOPFLOOR_USER", "test_op")
    monkeypatch.setenv("SHOPFLOOR_ROLE", "operator")
    result = create_ticket("CNC-01", "Operator tries to create a ticket", "low")
    assert result == {"error": "Permission denied: only technicians may create tickets."}


def latest_audit_row() -> dict:
    with get_connection() as conn:
        return conn.execute(
            "SELECT username, role, tool, arguments, outcome FROM audit_log ORDER BY id DESC LIMIT 1"
        ).fetchone()


def test_audit_logs_ok_call(monkeypatch):
    monkeypatch.setenv("SHOPFLOOR_USER", "audit_tester")
    get_machine_status("CNC-03")
    row = latest_audit_row()
    assert (row["username"], row["tool"], row["outcome"]) == ("audit_tester", "get_machine_status", "ok")
    assert row["arguments"] == {"machine_id": "CNC-03"}


def test_audit_logs_denied_call(monkeypatch):
    monkeypatch.setenv("SHOPFLOOR_USER", "audit_tester")
    monkeypatch.setenv("SHOPFLOOR_ROLE", "operator")
    create_ticket("CNC-01", "Operator tries again", "low")
    row = latest_audit_row()
    assert (row["role"], row["tool"], row["outcome"]) == ("operator", "create_ticket", "denied")
