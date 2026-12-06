-- ============================================================================
-- DXB AeroSchedule Engine - Corporate Schedules Repository Schema
-- 100% Synthetic Data Architecture for Passenger & Cargo Schedule Planning
-- ============================================================================

DROP TABLE IF EXISTS fact_validation_logs;
DROP TABLE IF EXISTS fact_slot_series;
DROP TABLE IF EXISTS fact_schedules;
DROP TABLE IF EXISTS dim_airports;
DROP TABLE IF EXISTS dim_aircraft;

-- 1. Fleet Master Dimension
CREATE TABLE dim_aircraft (
    tail_number         TEXT PRIMARY KEY,
    aircraft_type       TEXT NOT NULL,
    service_role        TEXT NOT NULL CHECK (service_role IN ('PAX', 'CARGO')),
    seat_capacity       INTEGER NOT NULL,
    cargo_tonnes        REAL NOT NULL,
    min_turnaround_mins INTEGER NOT NULL,
    max_daily_block_hrs REAL NOT NULL,
    home_base           TEXT NOT NULL DEFAULT 'DXB'
);

-- 2. Airport & Operational Constraints Dimension
CREATE TABLE dim_airports (
    iata_code           TEXT PRIMARY KEY,
    airport_name        TEXT NOT NULL,
    country             TEXT NOT NULL,
    utc_offset          TEXT NOT NULL,
    slot_level          TEXT NOT NULL CHECK (slot_level IN ('Level 1', 'Level 2', 'Level 3')),
    station_mgt_mins    INTEGER NOT NULL,
    curfew_start_utc    TEXT,
    curfew_end_utc      TEXT,
    notam_restriction   TEXT
);

-- 3. Corporate Schedules Repository (Passenger & Cargo Flight Legs)
CREATE TABLE fact_schedules (
    schedule_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    carrier_code        TEXT NOT NULL,
    flight_number       TEXT NOT NULL,
    service_type        TEXT NOT NULL CHECK (service_type IN ('J', 'F')),
    tail_number         TEXT NOT NULL,
    origin_iata         TEXT NOT NULL,
    dest_iata           TEXT NOT NULL,
    dep_date            TEXT NOT NULL,
    dep_time_utc        TEXT NOT NULL,
    arr_date            TEXT NOT NULL,
    arr_time_utc        TEXT NOT NULL,
    block_mins          INTEGER NOT NULL,
    operating_days      TEXT NOT NULL,
    schedule_status     TEXT NOT NULL DEFAULT 'DRAFT',
    FOREIGN KEY (tail_number) REFERENCES dim_aircraft(tail_number),
    FOREIGN KEY (origin_iata) REFERENCES dim_airports(iata_code),
    FOREIGN KEY (dest_iata)   REFERENCES dim_airports(iata_code)
);

-- 4. Seasonal Airport Slot Governance Ledger (IATA 80/20 Tracking)
CREATE TABLE fact_slot_series (
    slot_series_id      TEXT PRIMARY KEY,
    airport_iata        TEXT NOT NULL,
    flight_number       TEXT NOT NULL,
    slot_time_utc       TEXT NOT NULL,
    movement_type       TEXT NOT NULL CHECK (movement_type IN ('ARR', 'DEP')),
    season_code         TEXT NOT NULL,
    allocated_slots     INTEGER NOT NULL,
    operated_slots      INTEGER NOT NULL,
    canceled_slots      INTEGER NOT NULL,
    FOREIGN KEY (airport_iata) REFERENCES dim_airports(iata_code)
);

-- 5. Schedule Audit & Validation Exception Log
CREATE TABLE fact_validation_logs (
    log_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_timestamp_utc   TEXT NOT NULL,
    schedule_id         INTEGER,
    tail_number         TEXT,
    flight_number       TEXT,
    rule_category       TEXT NOT NULL,
    severity            TEXT NOT NULL CHECK (severity IN ('ERROR', 'WARNING', 'INFO')),
    description         TEXT NOT NULL
);
