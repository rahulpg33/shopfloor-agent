"""Tests for the web API. The agent is replaced by a fake, so no Ollama is needed."""

from fastapi.testclient import TestClient
from langgraph.errors import GraphRecursionError

from shopfloor_agent import api

client = TestClient(api.app)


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
    async def fake_run_agent(question: str) -> dict:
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
    async def stuck_agent(question: str) -> dict:
        raise GraphRecursionError("too many steps")

    monkeypatch.setattr(api, "run_agent", stuck_agent)

    assert client.post("/ask", json={"question": "Loop forever please"}).status_code == 504
