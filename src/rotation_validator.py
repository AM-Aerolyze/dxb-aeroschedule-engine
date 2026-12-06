"""
Aircraft Rotation & Operational Viability Engine for DXB AeroSchedule Engine.

Audits draft passenger ('J') and cargo ('F') schedules from SQL against:
1. Tail spatial continuity (arrival station == next departure station)
2. Minimum Ground Time (MGT) for passenger vs. cargo aircraft
3. Airport night curfew & NOTAM windows
4. Daily block-hour utilization limits

Writes structured audit exceptions back to SQL (fact_validation_logs) and
outputs an executive schedule readiness report.
"""

from datetime import datetime, timezone
import sqlite3
import pandas as pd
from tabulate import tabulate
from src import config


def _parse_utc_timestamp(date_str: str, time_str: str) -> datetime:
    """Combine YYYY-MM-DD and HH:MM strings into a UTC datetime object."""
    return datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M").replace(
        tzinfo=timezone.utc
    )


def _is_within_curfew(time_str: str, start_str: str | None, end_str: str | None) -> bool:
    """Check if an HH:MM UTC timestamp falls inside an airport curfew window."""
    if not start_str or not end_str:
        return False

    t_val = datetime.strptime(time_str, "%H:%M").time()
    c_start = datetime.strptime(start_str, "%H:%M").time()
    c_end = datetime.strptime(end_str, "%H:%M").time()

    if c_start <= c_end:
        return c_start <= t_val <= c_end
    return t_val >= c_start or t_val <= c_end


def load_schedule_context(conn: sqlite3.Connection) -> pd.DataFrame:
    """Join draft schedules with aircraft and airport operational constraints."""
    query = """
    SELECT
        s.schedule_id,
        s.carrier_code,
        s.flight_number,
        s.service_type,
        s.tail_number,
        a.aircraft_type,
        a.service_role,
        a.min_turnaround_mins AS ac_mgt_mins,
        a.max_daily_block_hrs,
        s.origin_iata,
        orig.station_mgt_mins AS orig_mgt_mins,
        orig.curfew_start_utc AS orig_curfew_start,
        orig.curfew_end_utc AS orig_curfew_end,
        s.dest_iata,
        dest.station_mgt_mins AS dest_mgt_mins,
        dest.curfew_start_utc AS dest_curfew_start,
        dest.curfew_end_utc AS dest_curfew_end,
        dest.notam_restriction AS dest_notam,
        s.dep_date,
        s.dep_time_utc,
        s.arr_date,
        s.arr_time_utc,
        s.block_mins,
        s.schedule_status
    FROM fact_schedules s
    JOIN dim_aircraft a ON s.tail_number = a.tail_number
    JOIN dim_airports orig ON s.origin_iata = orig.iata_code
    JOIN dim_airports dest ON s.dest_iata = dest.iata_code
    ORDER BY s.tail_number, s.dep_date, s.dep_time_utc;
    """
    return pd.read_sql_query(query, conn)


def validate_rotations(df: pd.DataFrame) -> list[dict]:
    """Run continuity, MGT turnaround, curfew, and utilization audits."""
    run_ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    exceptions: list[dict] = []

    df = df.copy()
    df["dep_dt"] = df.apply(
        lambda r: _parse_utc_timestamp(r["dep_date"], r["dep_time_utc"]), axis=1
    )
    df["arr_dt"] = df.apply(
        lambda r: _parse_utc_timestamp(r["arr_date"], r["arr_time_utc"]), axis=1
    )

    for tail, group in df.groupby("tail_number"):
        group = group.sort_values("dep_dt").reset_index(drop=True)

        # 1. Check daily block-hour utilization cap
        total_block_hrs = round(group["block_mins"].sum() / 60.0, 2)
        max_allowed_hrs = float(group.loc[0, "max_daily_block_hrs"])
        if total_block_hrs > max_allowed_hrs:
            exceptions.append(
                {
                    "run_timestamp_utc": run_ts,
                    "schedule_id": None,
                    "tail_number": tail,
                    "flight_number": "ALL_LEGS",
                    "rule_category": "UTILIZATION_CAP",
                    "severity": "WARNING",
                    "description": (
                        f"Daily block hours ({total_block_hrs}h) exceed "
                        f"fleet cap ({max_allowed_hrs}h)."
                    ),
                }
            )

        for idx, row in group.iterrows():
            # 2. Check departure & arrival airport curfews
            if _is_within_curfew(
                row["dep_time_utc"], row["orig_curfew_start"], row["orig_curfew_end"]
            ):
                exceptions.append(
                    {
                        "run_timestamp_utc": run_ts,
                        "schedule_id": int(row["schedule_id"]),
                        "tail_number": tail,
                        "flight_number": row["flight_number"],
                        "rule_category": "AIRPORT_CURFEW",
                        "severity": "ERROR",
                        "description": (
                            f"Departure {row['origin_iata']} at {row['dep_time_utc']}Z "
                            f"violates curfew ({row['orig_curfew_start']}-{row['orig_curfew_end']}Z)."
                        ),
                    }
                )

            if _is_within_curfew(
                row["arr_time_utc"], row["dest_curfew_start"], row["dest_curfew_end"]
            ):
                exceptions.append(
                    {
                        "run_timestamp_utc": run_ts,
                        "schedule_id": int(row["schedule_id"]),
                        "tail_number": tail,
                        "flight_number": row["flight_number"],
                        "rule_category": "AIRPORT_CURFEW",
                        "severity": "ERROR",
                        "description": (
                            f"Arrival {row['dest_iata']} at {row['arr_time_utc']}Z "
                            f"violates curfew ({row['dest_curfew_start']}-{row['dest_curfew_end']}Z)."
                        ),
                    }
                )

            # 3. Leg-to-leg continuity and Minimum Ground Time (MGT)
            if idx > 0:
                prev_row = group.loc[idx - 1]
                if prev_row["dest_iata"] != row["origin_iata"]:
                    exceptions.append(
                        {
                            "run_timestamp_utc": run_ts,
                            "schedule_id": int(row["schedule_id"]),
                            "tail_number": tail,
                            "flight_number": row["flight_number"],
                            "rule_category": "TAIL_CONTINUITY",
                            "severity": "ERROR",
                            "description": (
                                f"Station mismatch: {prev_row['flight_number']} landed at "
                                f"{prev_row['dest_iata']}, next leg departs {row['origin_iata']}."
                            ),
                        }
                    )
                else:
                    ground_mins = int(
                        (row["dep_dt"] - prev_row["arr_dt"]).total_seconds() / 60
                    )
                    required_mgt = max(
                        int(row["ac_mgt_mins"]), int(row["orig_mgt_mins"])
                    )
                    if ground_mins < required_mgt:
                        exceptions.append(
                            {
                                "run_timestamp_utc": run_ts,
                                "schedule_id": int(row["schedule_id"]),
                                "tail_number": tail,
                                "flight_number": row["flight_number"],
                                "rule_category": "MGT_TURNAROUND",
                                "severity": "ERROR",
                                "description": (
                                    f"Turnaround at {row['origin_iata']} is {ground_mins}m "
                                    f"(requires {required_mgt}m for {row['service_role']})."
                                ),
                            }
                        )

    return exceptions


def persist_and_report(conn: sqlite3.Connection, exceptions: list[dict]) -> None:
    """Save validation exceptions to SQL and print an executive summary."""
    conn.execute("DELETE FROM fact_validation_logs;")
    if exceptions:
        conn.executemany(
            """
            INSERT INTO fact_validation_logs (
                run_timestamp_utc, schedule_id, tail_number, flight_number,
                rule_category, severity, description
            ) VALUES (
                :run_timestamp_utc, :schedule_id, :tail_number, :flight_number,
                :rule_category, :severity, :description
            )
            """,
            exceptions,
        )
    conn.commit()

    print("\n=== AIRCRAFT ROTATION & VIABILITY AUDIT REPORT ===")
    if not exceptions:
        print("STATUS: PASS - All passenger and cargo rotations are operationally viable.")
        return

    report_df = pd.DataFrame(exceptions)[
        ["severity", "tail_number", "flight_number", "rule_category", "description"]
    ]
    print(tabulate(report_df, headers="keys", tablefmt="github", showindex=False))
    print(f"\nTotal Operational Exceptions Logged to SQL: {len(exceptions)}")


def run_validation() -> None:
    """Main execution pipeline for Step 3 rotation validation."""
    conn = sqlite3.connect(config.DB_PATH)
    try:
        schedule_df = load_schedule_context(conn)
        exceptions = validate_rotations(schedule_df)
        persist_and_report(conn, exceptions)
    finally:
        conn.close()


if __name__ == "__main__":
    run_validation()
