"""Tests for the web API. The agent is replaced by a fake, so no Ollama is needed."""

import pytest
from fastapi.testclient import TestClient
from langgraph.errors import GraphRecursionError

from shopfloor_agent import api

client = TestClient(api.app)


@pytest.fixture(autouse=True)
def logged_in_technician():
    """For every test: pretend a technician is logged in (no real token needed)."""
    api.app.dependency_overrides[api.get_current_user] = lambda: api.User(username="test_tech", role="technician")
    yield
    api.app.dependency_overrides.clear()


def test_no_token_gives_401():
    api.app.dependency_overrides.clear()  # this test wants the real guard
    assert client.get("/machines").status_code == 401
    assert client.get("/me").status_code == 401


def test_me_shows_logged_in_user():
    assert client.get("/me").json() == {"username": "test_tech", "role": "technician"}


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_machines_filter_by_status():
    response = client.get("/machines", params={"status": "down"})
    assert response.status_code == 200
    assert [m["id"] for m in response.json()] == ["WLD-01"]


def test_machines_rejects_unknown_status():
    assert client.get("/machines", params={"status": "broken"}).status_code == 422


def test_ask_rejects_too_short_question():
    assert client.post("/ask", json={"question": "hi"}).status_code == 422


def test_ask_returns_agent_answer(monkeypatch):
    async def fake_run_agent(question: str, username: str, role: str) -> dict:
        assert (username, role) == ("test_tech", "technician")  # the API passed the logged-in user
        return {"answer": f"Fake answer to: {question}", "tools_used": ["list_machines"], "seconds": 0.1}

    monkeypatch.setattr(api, "run_agent", fake_run_agent)

    response = client.post("/ask", json={"question": "Which machines are down?"})
    assert response.status_code == 200
    assert response.json() == {
        "answer": "Fake answer to: Which machines are down?",
        "tools_used": ["list_machines"],
        "seconds": 0.1,
    }


def test_ask_agent_too_many_steps_gives_504(monkeypatch):
    async def stuck_agent(question: str, username: str, role: str) -> dict:
        raise GraphRecursionError("too many steps")

    monkeypatch.setattr(api, "run_agent", stuck_agent)

    assert client.post("/ask", json={"question": "Loop forever please"}).status_code == 504


def test_audit_forbidden_for_operator():
    api.app.dependency_overrides[api.get_current_user] = lambda: api.User(username="test_op", role="operator")
    assert client.get("/audit").status_code == 403


def test_audit_readable_for_technician():
    response = client.get("/audit", params={"limit": 5})
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_audit_limit_is_checked():
    assert client.get("/audit", params={"limit": 0}).status_code == 422
