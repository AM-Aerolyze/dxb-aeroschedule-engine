"""
Database Builder & Synthetic Schedule Seeder for DXB AeroSchedule Engine.

Executes sql/schema.sql to initialize the SQLite Corporate Schedules Repository
and populates 100% synthetic passenger ('J') and cargo freighter ('F') rotations,
airport operational rules, and Level 3 slot series—including intentional
operational conflicts for validation testing.
"""

import sqlite3
from src import config


def get_connection() -> sqlite3.Connection:
    """Create a SQLite connection with foreign key enforcement enabled."""
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def initialize_schema(conn: sqlite3.Connection) -> None:
    """Execute DDL statements from sql/schema.sql."""
    schema_path = config.SQL_DIR / "schema.sql"
    schema_sql = schema_path.read_text(encoding="utf-8")
    conn.executescript(schema_sql)


def seed_reference_data(conn: sqlite3.Connection) -> None:
    """Populate dim_aircraft and dim_airports master tables."""
    aircraft_rows = [
        ("A6-SIM1", "B738", "PAX", 174, 2.5, 45, 14.5, "DXB"),
        ("A6-SIM2", "B38M", "PAX", 166, 2.8, 45, 15.0, "DXB"),
        ("A6-SIM3", "B38M", "PAX", 166, 2.8, 45, 15.0, "DXB"),
        ("A6-SIMF", "B73F", "CARGO", 0, 23.9, 90, 13.5, "DXB"),
    ]
    conn.executemany(
        """
        INSERT INTO dim_aircraft (
            tail_number, aircraft_type, service_role, seat_capacity,
            cargo_tonnes, min_turnaround_mins, max_daily_block_hrs, home_base
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        aircraft_rows,
    )

    airport_rows = [
        ("DXB", "Dubai International", "UAE", "+0400", "Level 3", 50, None, None, None),
        ("AMM", "Queen Alia International", "Jordan", "+0300", "Level 2", 45, None, None, None),
        ("KWI", "Kuwait International", "Kuwait", "+0300", "Level 3", 45, None, None, None),
        ("DOH", "Hamad International", "Qatar", "+0300", "Level 3", 45, None, None, None),
        ("IST", "Istanbul Airport", "Turkey", "+0300", "Level 3", 55, "01:00", "03:30", "RWY Night Closure 0100-0330Z"),
        ("NBO", "Jomo Kenyatta International", "Kenya", "+0300", "Level 2", 90, None, None, "Cargo Apron Stand Limit"),
        ("ADD", "Bole International", "Ethiopia", "+0300", "Level 2", 85, None, None, None),
    ]
    conn.executemany(
        """
        INSERT INTO dim_airports (
            iata_code, airport_name, country, utc_offset, slot_level,
            station_mgt_mins, curfew_start_utc, curfew_end_utc, notam_restriction
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        airport_rows,
    )


def seed_schedules_and_slots(conn: sqlite3.Connection) -> None:
    """Populate fact_schedules (passenger & cargo) and fact_slot_series."""
    # Columns: carrier, flt_no, svc_type, tail, orig, dest, dep_d, dep_t, arr_d, arr_t, blk, days, status
    schedule_rows = [
        # --- Tail A6-SIM1 (PAX B738): Clean morning wave + Intentional MGT breach at AMM ---
        ("FZ", "FZ101", "J", "A6-SIM1", "DXB", "AMM", "2026-12-07", "04:00", "2026-12-07", "07:15", 195, "1234567", "DRAFT"),
        ("FZ", "FZ102", "J", "A6-SIM1", "AMM", "DXB", "2026-12-07", "07:45", "2026-12-07", "10:45", 180, "1234567", "DRAFT"),  # CONFLICT 1: 30m turn < 45m MGT
        ("FZ", "FZ105", "J", "A6-SIM1", "DXB", "DOH", "2026-12-07", "12:00", "2026-12-07", "13:15", 75, "1234567", "DRAFT"),
        ("FZ", "FZ106", "J", "A6-SIM1", "DOH", "DXB", "2026-12-07", "14:15", "2026-12-07", "15:30", 75, "1234567", "DRAFT"),

        # --- Tail A6-SIM2 (PAX B38M): Intentional Tail Continuity Break (KWI -> DOH) ---
        ("FZ", "FZ201", "J", "A6-SIM2", "DXB", "KWI", "2026-12-07", "05:00", "2026-12-07", "06:45", 105, "1234567", "DRAFT"),
        ("FZ", "FZ204", "J", "A6-SIM2", "DOH", "DXB", "2026-12-07", "08:30", "2026-12-07", "09:45", 75, "1234567", "DRAFT"),   # CONFLICT 2: Aircraft is in KWI, not DOH!

        # --- Tail A6-SIM3 (PAX B38M): Clean wave + Intentional Curfew Breach at IST ---
        ("FZ", "FZ301", "J", "A6-SIM3", "DXB", "KWI", "2026-12-07", "10:00", "2026-12-07", "11:45", 105, "1234567", "DRAFT"),
        ("FZ", "FZ302", "J", "A6-SIM3", "KWI", "DXB", "2026-12-07", "12:45", "2026-12-07", "14:25", 100, "1234567", "DRAFT"),
        ("FZ", "FZ412", "J", "A6-SIM3", "DXB", "IST", "2026-12-07", "21:30", "2026-12-08", "02:15", 285, "1234567", "DRAFT"),  # CONFLICT 3: Arrives 02:15Z inside IST 01:00-03:30Z curfew

        # --- Tail A6-SIMF (CARGO B73F): Freighter rotation with MGT Breach at NBO ---
        ("FZ", "FZ901", "F", "A6-SIMF", "DXB", "NBO", "2026-12-07", "02:00", "2026-12-07", "07:10", 310, "1357", "DRAFT"),
        ("FZ", "FZ902", "F", "A6-SIMF", "NBO", "ADD", "2026-12-07", "08:05", "2026-12-07", "10:05", 120, "1357", "DRAFT"),     # CONFLICT 4: 55m turn < 90m Freighter MGT
        ("FZ", "FZ903", "F", "A6-SIMF", "ADD", "DXB", "2026-12-07", "11:45", "2026-12-07", "16:15", 270, "1357", "DRAFT"),
    ]
    conn.executemany(
        """
        INSERT INTO fact_schedules (
            carrier_code, flight_number, service_type, tail_number,
            origin_iata, dest_iata, dep_date, dep_time_utc,
            arr_date, arr_time_utc, block_mins, operating_days, schedule_status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        schedule_rows,
    )

    # Level 3 Airport Slot Series (W26 Season)
    slot_rows = [
        ("SLOT-DXB-101D", "DXB", "FZ101", "04:00", "DEP", "W26", 100, 94, 6),   # 94.0% - Healthy
        ("SLOT-KWI-201A", "KWI", "FZ201", "06:45", "ARR", "W26", 80, 66, 14),   # 82.5% - Warning Zone (<83.5%)
        ("SLOT-IST-412A", "IST", "FZ412", "02:15", "ARR", "W26", 60, 46, 14),   # 76.7% - CRITICAL BREACH (<80% Historic Loss!)
        ("SLOT-DOH-105A", "DOH", "FZ105", "13:15", "ARR", "W26", 90, 81, 9),    # 90.0% - Healthy
    ]
    conn.executemany(
        """
        INSERT INTO fact_slot_series (
            slot_series_id, airport_iata, flight_number, slot_time_utc,
            movement_type, season_code, allocated_slots, operated_slots, canceled_slots
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        slot_rows,
    )


def build_database() -> None:
    """Orchestrate database creation and seed verification."""
    conn = get_connection()
    try:
        initialize_schema(conn)
        seed_reference_data(conn)
        seed_schedules_and_slots(conn)
        conn.commit()

        counts = {}
        for table in ["dim_aircraft", "dim_airports", "fact_schedules", "fact_slot_series"]:
            cur = conn.execute(f"SELECT COUNT(*) FROM {table}")
            counts[table] = cur.fetchone()[0]

        print("Corporate Schedules Repository initialized successfully:")
        for tbl, cnt in counts.items():
            print(f"  - {tbl}: {cnt} records")
    finally:
        conn.close()


if __name__ == "__main__":
    build_database()
