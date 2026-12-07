-- Users with roles, and an audit log of every tool call.
-- Runs automatically on the database's first start (empty volume).

CREATE TABLE users (
    username      TEXT PRIMARY KEY,
    password_hash TEXT NOT NULL,                       -- argon2 hash, never the password
    role          TEXT NOT NULL CHECK (role IN ('operator', 'technician')),
    full_name     TEXT NOT NULL
);

CREATE TABLE audit_log (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username   TEXT NOT NULL,
    role       TEXT NOT NULL,
    tool       TEXT NOT NULL,
    arguments  JSONB NOT NULL,                          -- the inputs, as JSON
    outcome    TEXT NOT NULL CHECK (outcome IN ('ok', 'error', 'denied')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);