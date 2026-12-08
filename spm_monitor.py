import csv
import random
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

DB_PATH = Path("data/dxb_schedules.db")
SQL_PATH = Path("sql/v2_spm_slot_monitoring.sql")
BI_EXPORT_PATH = Path("powerbi/data/fact_spm_drift.csv")

TOLERANCE_MINS = 15  # Standard Level 3 Coordinator ±15m SAL tolerance band


@dataclass
class SlotSeriesProfile:
    slot_series_id: str
    flight_number: str
    airport_iata: str
    movement_type: str
    allocated_utc: str
    operated_count: int
    mean_shift_mins: float  # Simulates systemic schedule drift vs. random noise
    std_dev_mins: float
    primary_iata_code: str


# Mirrors your exact W26 Slot Series from Section 4 of the Executive Report
W26_SERIES_PROFILES = [
    SlotSeriesProfile("SLOT-IST-412A", "FZ412", "IST", "ARR", "03:45", 46, 2.0, 7.5, "81"),
    SlotSeriesProfile("SLOT-KWI-201A", "FZ201", "KWI", "ARR", "06:15", 66, 8.5, 9.0, "89"),
    SlotSeriesProfile("SLOT-DOH-105A", "FZ105", "DOH", "ARR", "13:15", 81, -1.5, 6.5, "00"),
    SlotSeriesProfile("SLOT-DXB-101D", "FZ101", "DXB", "DEP", "04:00", 94, 19.5, 8.0, "87"),
]


def _add_minutes(hhmm: str, delta_mins: int) -> str:
    base = datetime.strptime(hhmm, "%H:%M")
    return (base + timedelta(minutes=delta_mins)).strftime("%H:%M")


def run_spm_monitoring(seed: int = 42) -> list[dict]:
    rng = random.Random(seed)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    BI_EXPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript(SQL_PATH.read_text(encoding="utf-8"))
        conn.execute("DELETE FROM fact_slot_actuals_log;")

        records = []
        start_date = datetime(2026, 10, 25)  # Start of IATA W26 Season

        for profile in W26_SERIES_PROFILES:
            for day_offset in range(profile.operated_count):
                op_date = (start_date + timedelta(days=day_offset)).strftime("%Y-%m-%d")
                drift = round(rng.gauss(profile.mean_shift_mins, profile.std_dev_mins))
                actual_utc = _add_minutes(profile.allocated_utc, drift)
                is_off_slot = 1 if abs(drift) > TOLERANCE_MINS else 0
                delay_code = profile.primary_iata_code if is_off_slot else "00"

                records.append((
                    profile.slot_series_id,
                    profile.flight_number,
                    profile.airport_iata,
                    profile.movement_type,
                    op_date,
                    profile.allocated_utc,
                    actual_utc,
                    drift,
                    TOLERANCE_MINS,
                    is_off_slot,
                    delay_code,
                ))

        conn.executemany(
            """
            INSERT INTO fact_slot_actuals_log (
                slot_series_id, flight_number, airport_iata, movement_type,
                op_date, allocated_slot_utc, actual_block_utc, drift_minutes,
                tolerance_band_mins, is_off_slot, delay_code_iata
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            records,
        )
        conn.commit()

        conn.row_factory = sqlite3.Row
        summary_rows = [
            dict(row) for row in conn.execute("SELECT * FROM vw_bi_fact_spm_drift ORDER BY off_slot_rate_pct DESC;")
        ]

    # Export Star-Schema table for Power BI dashboard
    if summary_rows:
        with BI_EXPORT_PATH.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=summary_rows[0].keys())
            writer.writeheader()
            writer.writerows(summary_rows)

    return summary_rows


if __name__ == "__main__":
    results = run_spm_monitoring()
    print("\n=== IATA WASG CHAPTER 9: SLOT PERFORMANCE MONITORING (SPM) AUDIT ===")
    for r in results:
        print(
            f"{r['slot_series_id']} ({r['flight_number']} {r['airport_iata']} {r['movement_type']}) | "
            f"Off-Slot: {r['off_slot_rate_pct']}% ({r['off_slot_ops']}/{r['monitored_operations']}) | "
            f"Mean Bias: {r['mean_signed_bias_mins']:+}m | Status: {r['spm_compliance_status']}"
        )
