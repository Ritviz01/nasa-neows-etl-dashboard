-- 1. Schemas for operational run tracking and clean analytics storage
CREATE SCHEMA IF NOT EXISTS ops;
CREATE SCHEMA IF NOT EXISTS analytics;

-- 2. Operational fetch run logs
CREATE TABLE IF NOT EXISTS ops.fetch_runs (
    run_id         BIGSERIAL PRIMARY KEY,
    start_date     DATE NOT NULL,
    end_date       DATE NOT NULL,
    fetched_count  INTEGER NOT NULL DEFAULT 0,
    loaded_count   INTEGER NOT NULL DEFAULT 0,
    status         TEXT NOT NULL DEFAULT 'RUNNING',
    error_message  TEXT,
    started_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at    TIMESTAMPTZ
);

-- 3. Cleaned & deduplicated Near-Earth Objects analytics table
CREATE TABLE IF NOT EXISTS analytics.near_earth_objects (
    neo_id             TEXT NOT NULL,
    approach_date      DATE NOT NULL,
    neo_name           TEXT NOT NULL,
    is_hazardous       BOOLEAN NOT NULL DEFAULT FALSE,
    est_diameter_min_m NUMERIC(12, 2) NOT NULL DEFAULT 0,
    est_diameter_max_m NUMERIC(12, 2) NOT NULL DEFAULT 0,
    velocity_kmh       NUMERIC(14, 2) NOT NULL DEFAULT 0,
    miss_distance_km   NUMERIC(16, 2) NOT NULL DEFAULT 0,
    nasa_jpl_url       TEXT,
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (neo_id, approach_date)
);

-- Helpful index for dashboard sorting/filtering by approach date and hazard flag
CREATE INDEX IF NOT EXISTS idx_neo_approach_date
    ON analytics.near_earth_objects (approach_date DESC);

CREATE INDEX IF NOT EXISTS idx_neo_hazardous
    ON analytics.near_earth_objects (is_hazardous);
    