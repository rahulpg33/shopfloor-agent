"""Password hashing (argon2 via pwdlib), login check and JWT tokens."""

import os
from datetime import UTC, datetime, timedelta

import jwt
from dotenv import load_dotenv
from pwdlib import PasswordHash

from shopfloor_agent.db import get_connection

load_dotenv()

password_hasher = PasswordHash.recommended()  # argon2id with safe default settings
JWT_ALGORITHM = "HS256"
TOKEN_MINUTES = 30
# Used when a username does not exist, so a wrong username takes as long as a wrong password.
_DUMMY_HASH = password_hasher.hash("dummy-password-for-equal-timing")


def hash_password(password: str) -> str:
    """Turn a password into a salted argon2 hash (one-way)."""
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Check a typed password against a stored hash."""
    return password_hasher.verify(password, password_hash)


def authenticate(username: str, password: str) -> dict | None:
    """Return the user if username and password are correct, otherwise None."""
    with get_connection() as conn:
        user = conn.execute(
            "SELECT username, password_hash, role, full_name FROM users WHERE username = %s", (username,)
        ).fetchone()
    if user is None:
        verify_password(password, _DUMMY_HASH)  # same work as a real check
        return None
    if not verify_password(password, user["password_hash"]):
        return None
    return user


def _secret() -> str:
    secret = os.environ.get("JWT_SECRET", "")
    if len(secret) < 32:
        raise RuntimeError("JWT_SECRET is missing or too short (min. 32 characters). Set it in .env.")
    return secret


def create_access_token(username: str, role: str) -> str:
    """Create a signed JWT that says who the user is and which role they have, valid for 30 minutes."""
    now = datetime.now(UTC)
    payload = {"sub": username, "role": role, "iat": now, "exp": now + timedelta(minutes=TOKEN_MINUTES)}
    return jwt.encode(payload, _secret(), algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Check the signature and expiry and return the payload. Raises jwt.InvalidTokenError if anything is wrong."""
    return jwt.decode(token, _secret(), algorithms=[JWT_ALGORITHM])
