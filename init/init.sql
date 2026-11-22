CREATE SCHEMA IF NOT EXISTS stg;

CREATE TABLE IF NOT EXISTS stg.characters (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    status TEXT NOT NULL,
    species TEXT NOT NULL,
    type TEXT,
    gender TEXT NOT NULL,
    origin_name TEXT NOT NULL,
    location_name TEXT NOT NULL,
    episode_count INTEGER NOT NULL,
    created TIMESTAMPTZ NOT NULL,
    loaded_at TIMESTAMPTZ DEFAULT now()
);
