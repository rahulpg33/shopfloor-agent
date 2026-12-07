"""Password hashing (argon2 via pwdlib). Later also JWT tokens."""

from pwdlib import PasswordHash

password_hasher = PasswordHash.recommended()  # argon2id with safe default settings


def hash_password(password: str) -> str:
    """Turn a password into a salted argon2 hash (one-way)."""
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Check a typed password against a stored hash."""
    return password_hasher.verify(password, password_hash)
