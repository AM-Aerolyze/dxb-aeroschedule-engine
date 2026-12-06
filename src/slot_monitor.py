"""
Airport Slot Governance & IATA SCR Generator for DXB AeroSchedule Engine.

Executes sql/slot_analytics.sql to evaluate Level 3 slot utilization against
the IATA 80/20 historic precedence rule, flags at-risk series, and generates
authentic IATA Chapter 6 SCR (Slot Clearance Request) teletype messages for
tactical schedule timing adjustments.
"""

import sqlite3
import pandas as pd
from tabulate import tabulate
from src import config


def evaluate_slot_portfolio(conn: sqlite3.Connection) -> pd.DataFrame:
    """Run sql/slot_analytics.sql and return slot governance metrics."""
    sql_path = config.SQL_DIR / "slot_analytics.sql"
    query = sql_path.read_text(encoding="utf-8")
    return pd.read_sql_query(query, conn)


def generate_scr_message(
    airport_iata: str,
    season_code: str,
    flight_number: str,
    old_time_utc: str,
    new_time_utc: str,
    aircraft_seats: int = 166,
    aircraft_type: str = "73H",
) -> str:
    """Format a standard IATA SCR (Slot Clearance Request) schedule-change teletype."""
    old_hhmm = old_time_utc.replace(":", "")
    new_hhmm = new_time_utc.replace(":", "")

    scr_lines = [
        "SCR",
        f"{season_code}",
        "06DEC",
        f"{airport_iata}",
        f"C {flight_number} 07DEC13DEC 1234567 {aircraft_seats:03d}{aircraft_type} DXB{old_hhmm} J",
        f"R {flight_number} 07DEC13DEC 1234567 {aircraft_seats:03d}{aircraft_type} DXB{new_hhmm} J",
        "SI TACTICAL RETIME TO CLEAR RUNWAY NIGHT CURFEW WINDOW",
    ]
    return "\n".join(scr_lines)


def run_slot_governance() -> None:
    """Execute slot utilization audit and output SCR compliance actions."""
    conn = sqlite3.connect(config.DB_PATH)
    try:
        slot_df = evaluate_slot_portfolio(conn)

        print("\n=== IATA 80/20 AIRPORT SLOT GOVERNANCE REPORT ===")
        display_cols = [
            "slot_series_id",
            "airport_iata",
            "flight_number",
            "allocated_slots",
            "operated_slots",
            "utilization_pct",
            "safety_margin_flights",
            "governance_status",
        ]
        print(
            tabulate(
                slot_df[display_cols],
                headers="keys",
                tablefmt="github",
                showindex=False,
            )
        )

        # Generate tactical SCR message for retimed IST arrival (FZ412: 02:15Z -> 03:45Z)
        scr_msg = generate_scr_message(
            airport_iata="IST",
            season_code=config.SEASON_CODE,
            flight_number="FZ412",
            old_time_utc="02:15",
            new_time_utc="03:45",
        )
        print("\n=== GENERATED IATA SCR (SLOT CLEARANCE REQUEST) TELETYPE ===")
        print(scr_msg)
    finally:
        conn.close()


if __name__ == "__main__":
    run_slot_governance()
