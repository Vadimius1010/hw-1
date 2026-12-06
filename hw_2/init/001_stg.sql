CREATE SCHEMA IF NOT EXISTS stg;
CREATE SCHEMA IF NOT EXISTS ods;
CREATE SCHEMA IF NOT EXISTS dds;
CREATE SCHEMA IF NOT EXISTS etl;
CREATE SCHEMA IF NOT EXISTS dq;

CREATE TABLE IF NOT EXISTS stg.characters_raw (
    batch_id TEXT NOT NULL,
    character_id INTEGER NOT NULL,
    payload JSONB NOT NULL,
    loaded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (batch_id, character_id)
);

CREATE TABLE IF NOT EXISTS etl.batch_progress (
    batch_id TEXT PRIMARY KEY,
    row_count INTEGER NOT NULL,
    loaded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS dq.bad_rows (
    id INTEGER,
    name TEXT,
    status TEXT
);
