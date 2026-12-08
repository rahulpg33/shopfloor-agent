"""Login and token tests with a real user in the database and real JWTs (no fake guard)."""

import base64
import json
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from shopfloor_agent import api
from shopfloor_agent.db import get_connection
from shopfloor_agent.security import JWT_ALGORITHM, _secret, create_access_token, hash_password

client = TestClient(api.app)
PASSWORD = "test-password-123"


@pytest.fixture
def test_user():
    """A throw-away operator that exists only during one test."""
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO users (username, password_hash, role, full_name) VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (username) DO NOTHING",
            ("pytest_op", hash_password(PASSWORD), "operator", "Pytest Operator"),
        )
    yield "pytest_op"
    with get_connection() as conn:
        conn.execute("DELETE FROM users WHERE username = %s", ("pytest_op",))


def login(username: str, password: str):
    return client.post("/token", data={"username": username, "password": password})


def me(token: str):
    return client.get("/me", headers={"Authorization": f"Bearer {token}"})


def test_login_success_gives_working_token(test_user):
    response = login(test_user, PASSWORD)
    assert response.status_code == 200
    assert me(response.json()["access_token"]).json() == {"username": "pytest_op", "role": "operator"}


def test_wrong_password_and_unknown_user_look_the_same(test_user):
    wrong_password = login(test_user, "wrong-password")
    unknown_user = login("nobody_here", PASSWORD)
    assert wrong_password.status_code == unknown_user.status_code == 401
    assert wrong_password.json() == unknown_user.json()  # attacker learns nothing


def test_expired_token_is_rejected():
    past = datetime.now(UTC) - timedelta(minutes=5)
    token = jwt.encode({"sub": "pytest_op", "role": "operator", "exp": past}, _secret(), algorithm=JWT_ALGORITHM)
    assert me(token).status_code == 401


def test_tampered_token_is_rejected():
    header, _payload, signature = create_access_token("pytest_op", "operator").split(".")
    # The attack: write a new payload that says "technician", keep the old signature.
    future = int((datetime.now(UTC) + timedelta(minutes=30)).timestamp())
    fake = {"sub": "pytest_op", "role": "technician", "exp": future}
    fake_payload = base64.urlsafe_b64encode(json.dumps(fake).encode()).rstrip(b"=").decode()
    assert me(f"{header}.{fake_payload}.{signature}").status_code == 401
