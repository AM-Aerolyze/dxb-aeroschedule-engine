"""
IATA SSIM Chapter 7 Schedule Generator & Validator for DXB AeroSchedule Engine.

Extracts 'APPROVED' passenger ('J') and cargo freighter ('F') schedules from the
SQL Corporate Schedules Repository, formats fixed-width 200-character IATA SSIM
records (Types 1, 2, 3, and 5), validates record integrity and line lengths,
and publishes the distribution file to output/ssim/.
"""

from datetime import datetime, timezone
import sqlite3
import pandas as pd
from src import config

IATA_EQUIP_MAP = {
    "B738": "738",
    "B38M": "7M8",
    "B73F": "73F",
}


def _format_ssim_date(iso_date: str) -> str:
    """Convert YYYY-MM-DD to IATA DDMMMYY format (e.g., 2026-12-07 -> 07DEC26)."""
    dt = datetime.strptime(iso_date, "%Y-%m-%d")
    return dt.strftime("%d%b%y").upper()


def _format_operating_days(days_str: str) -> str:
    """Pad operating days into strict 7-character IATA positional format (1234567)."""
    return "".join(d if d in days_str else " " for d in "1234567")


def _pad_record(raw_line: str, serial_num: int) -> str:
    """Pad/truncate body to 194 chars and append 6-digit record serial (200 chars)."""
    body = raw_line[:194].ljust(194)
    return f"{body}{serial_num:06d}"


def build_ssim_records(df: pd.DataFrame) -> list[str]:
    """Generate fixed-width 200-char IATA SSIM Chapter 7 records."""
    records: list[str] = []
    serial = 1

    # Record Type 1: Header Record
    rec1_body = "1AIRLINE STANDARD SCHEDULE DATA SET" + (" " * 156) + "001"
    records.append(_pad_record(rec1_body, serial))
    serial += 1

    # Record Type 2: Carrier Record
    start_ssim = _format_ssim_date(config.SCHEDULE_START_DATE)
    end_ssim = _format_ssim_date(config.SCHEDULE_END_DATE)
    created_ssim = datetime.now(timezone.utc).strftime("%d%b%y").upper()
    rec2_body = (
        f"2U{config.CARRIER_CODE:<3}  0008    "
        f"{start_ssim}{end_ssim}{created_ssim}"
        f"{config.AIRLINE_NAME[:29]:<29}"
        f"P{config.SEASON_CODE:<3}"
    )
    records.append(_pad_record(rec2_body, serial))
    serial += 1

    # Record Type 3: Flight Leg Records (Passenger 'J' and Cargo 'F')
    for _, row in df.iterrows():
        flt_num_digits = "".join(ch for ch in row["flight_number"] if ch.isdigit())
        flt_num_padded = f"{int(flt_num_digits):04d}"
        leg_seq = "01"
        svc_type = row["service_type"]
        op_days = _format_operating_days(row["operating_days"])

        orig = row["origin_iata"]
        dep_hhmm = row["dep_time_utc"].replace(":", "")
        orig_offset = row["orig_offset"]

        dest = row["dest_iata"]
        arr_hhmm = row["arr_time_utc"].replace(":", "")
        dest_offset = row["dest_offset"]
        next_day_ind = "1" if row["arr_date"] > row["dep_date"] else " "

        equip_code = IATA_EQUIP_MAP.get(row["aircraft_type"], "738")
        prbd = "Y" if svc_type == "J" else "F"

        rec3_body = (
            f"3 {config.CARRIER_CODE:<3}{flt_num_padded}{leg_seq}{svc_type}"
            f"{start_ssim}{end_ssim}{op_days} "
            f"{orig}{dep_hhmm}{dep_hhmm}{orig_offset}  "
            f"{dest}{arr_hhmm}{arr_hhmm}{dest_offset}{next_day_ind} "
            f"{equip_code:<3}{prbd:<20}"
        )
        records.append(_pad_record(rec3_body, serial))
        serial += 1

    # Record Type 5: Trailer Record
    rec5_body = f"5 {config.CARRIER_CODE:<3} {created_ssim}" + (" " * 175) + f"{serial:06d}E"
    records.append(_pad_record(rec5_body, serial))

    return records


def validate_ssim_lines(records: list[str]) -> None:
    """Verify every SSIM line is strictly 200 characters and starts with valid type."""
    if len(records) < 4:
        raise ValueError("SSIM file must contain Header, Carrier, Flight, and Trailer records.")

    for idx, line in enumerate(records, start=1):
        if len(line) != 200:
            raise ValueError(f"SSIM Line {idx} length is {len(line)} (expected 200).")
        if line[0] not in {"1", "2", "3", "5"}:
            raise ValueError(f"SSIM Line {idx} has invalid record type '{line[0]}'.")


def run_ssim_publication() -> None:
    """Extract approved flights, build & validate SSIM file, and publish to output."""
    conn = sqlite3.connect(config.DB_PATH)
    try:
        query = """
        SELECT
            s.carrier_code,
            s.flight_number,
            s.service_type,
            a.aircraft_type,
            s.origin_iata,
            orig.utc_offset AS orig_offset,
            s.dest_iata,
            dest.utc_offset AS dest_offset,
            s.dep_date,
            s.dep_time_utc,
            s.arr_date,
            s.arr_time_utc,
            s.operating_days
        FROM fact_schedules s
        JOIN dim_aircraft a ON s.tail_number = a.tail_number
        JOIN dim_airports orig ON s.origin_iata = orig.iata_code
        JOIN dim_airports dest ON s.dest_iata = dest.iata_code
        WHERE s.schedule_status = 'APPROVED'
        ORDER BY s.flight_number, s.dep_date, s.dep_time_utc;
        """
        approved_df = pd.read_sql_query(query, conn)
        if approved_df.empty:
            raise RuntimeError("No APPROVED flights found. Run schedule_optimizer first.")

        ssim_records = build_ssim_records(approved_df)
        validate_ssim_lines(ssim_records)

        config.OUTPUT_SSIM_DIR.mkdir(parents=True, exist_ok=True)
        out_file = config.OUTPUT_SSIM_DIR / f"{config.CARRIER_CODE}_{config.SEASON_CODE}_APPROVED.ssim"
        out_file.write_text("\n".join(ssim_records) + "\n", encoding="ascii")

        pax_count = int((approved_df["service_type"] == "J").sum())
        cargo_count = int((approved_df["service_type"] == "F").sum())

        print("\n=== IATA SSIM CHAPTER 7 PUBLICATION SUMMARY ===")
        print(f"  * Output File        : {out_file}")
        print(f"  * Total SSIM Lines   : {len(ssim_records)} (All verified 200-char ASCII)")
        print(f"  * Passenger Legs (J) : {pax_count}")
        print(f"  * Cargo Legs (F)     : {cargo_count}")
        print("\nSample SSIM Record Type 3 Lines (First 95 chars):")
        for rec in ssim_records[2:6]:
            print(f"  {rec[:95]}...")
    finally:
        conn.close()


if __name__ == "__main__":
    run_ssim_publication()
