"""Create or update a user. The password is asked for and only its hash is stored.

Usage: uv run python scripts/create_user.py <username> <operator|technician> "<Full Name>"
"""

import getpass
import sys

from shopfloor_agent.db import get_connection
from shopfloor_agent.security import hash_password


def main() -> None:
    if len(sys.argv) != 4 or sys.argv[2] not in ("operator", "technician"):
        sys.exit('Usage: create_user.py <username> <operator|technician> "<Full Name>"')
    username, role, full_name = sys.argv[1:]

    password = getpass.getpass(f"Password for {username} (min. 8 characters, not shown): ")
    if len(password) < 8:
        sys.exit("Password must be at least 8 characters.")

    hashed = hash_password(password)
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO users (username, password_hash, role, full_name) VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (username) DO UPDATE "
            "SET password_hash = EXCLUDED.password_hash, role = EXCLUDED.role, full_name = EXCLUDED.full_name",
            (username, hashed, role, full_name),
        )
    print(f"Saved user '{username}' with role '{role}'. Stored hash starts with: {hashed[:30]}...")


if __name__ == "__main__":
    main()
