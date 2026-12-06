"""
Operational Master Configuration for DXB AeroSchedule Engine.

Defines synthetic carrier identity, Boeing 737 passenger & freighter fleet
parameters, Minimum Ground Time (MGT) rules, hub maintenance windows, and
IATA slot governance thresholds. All data is 100% synthetic for portfolio
and practice simulation.
"""

from pathlib import Path

# --- Project Directory Paths ---
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
SQL_DIR = BASE_DIR / "sql"
OUTPUT_SSIM_DIR = BASE_DIR / "output" / "ssim"
OUTPUT_REPORTS_DIR = BASE_DIR / "output" / "reports"
DB_PATH = DATA_DIR / "dxb_schedules.db"

# --- Simulated Carrier Profile (100% Synthetic) ---
CARRIER_CODE = "FZ"
AIRLINE_NAME = "DXB AeroConnect (Simulated)"
HUB_AIRPORT = "DXB"
SEASON_CODE = "W26"
SCHEDULE_START_DATE = "2026-12-07"
SCHEDULE_END_DATE = "2026-12-13"

# --- Fleet Technical & Operational Constraints ---
FLEET_SPECS = {
    "B738": {
        "name": "Boeing 737-800 (Passenger)",
        "role": "PAX",
        "seat_capacity": 174,
        "cargo_tonnes": 2.5,
        "min_turnaround_mins": 45,
        "max_daily_block_hrs": 14.5,
    },
    "B38M": {
        "name": "Boeing 737 MAX 8 (Passenger)",
        "role": "PAX",
        "seat_capacity": 166,
        "cargo_tonnes": 2.8,
        "min_turnaround_mins": 45,
        "max_daily_block_hrs": 15.0,
    },
    "B73F": {
        "name": "Boeing 737-800BCF (Freighter)",
        "role": "CARGO",
        "seat_capacity": 0,
        "cargo_tonnes": 23.9,
        "min_turnaround_mins": 90,
        "max_daily_block_hrs": 13.5,
    },
}

# --- Hub Maintenance & Crew Legality Windows (UTC) ---
DXB_MAINTENANCE_WINDOW_UTC = ("21:00", "01:30")
MIN_MAINTENANCE_GROUND_MINS = 240
MAX_CREW_FLIGHT_DUTY_MINS = 720

# --- IATA Airport Slot Governance Rules ---
SLOT_HISTORIC_THRESHOLD_PCT = 80.0
SLOT_WARNING_THRESHOLD_PCT = 83.5
