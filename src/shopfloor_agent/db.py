"""Database connection helper for shopfloor-agent."""

import os

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

load_dotenv()  # reads .env from the project folder into environment variables


def get_connection() -> psycopg.Connection:
    """Open a new connection to the factory database using settings from .env."""
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        dbname=os.environ["POSTGRES_DB"],
        row_factory=dict_row,  # rows come back as {"id": ..., "name": ...}
    )


if __name__ == "__main__":
    # Quick self-test: print all machines
    with get_connection() as conn:
        rows = conn.execute("SELECT id, name, status FROM machines ORDER BY id").fetchall()
    for row in rows:
        print(row)
