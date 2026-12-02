-- Schema for the fictional factory "Werk Nord".
-- Runs automatically on the database's first start (empty volume).

CREATE TABLE machines (
    id               TEXT PRIMARY KEY,                    -- e.g. 'CNC-03'
    name             TEXT NOT NULL,
    machine_type     TEXT NOT NULL,                       -- links machines to fitting spare parts
    line             TEXT NOT NULL,                       -- production line or area
    status           TEXT NOT NULL
                     CHECK (status IN ('running', 'warning', 'down', 'maintenance')),
    operating_hours  INTEGER NOT NULL CHECK (operating_hours >= 0),
    last_maintenance DATE
);

CREATE TABLE tickets (
    id          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    machine_id  TEXT NOT NULL REFERENCES machines(id),   -- foreign key: must be a real machine
    title       TEXT NOT NULL,
    priority    TEXT NOT NULL CHECK (priority IN ('low', 'medium', 'high')),
    status      TEXT NOT NULL DEFAULT 'open'
                CHECK (status IN ('open', 'in_progress', 'closed')),
    created_by  TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE spare_parts (
    id           TEXT PRIMARY KEY,                        -- e.g. 'P-1042'
    name         TEXT NOT NULL,
    machine_type TEXT NOT NULL,                           -- which machine type it fits
    quantity     INTEGER NOT NULL CHECK (quantity >= 0),
    location     TEXT NOT NULL
);