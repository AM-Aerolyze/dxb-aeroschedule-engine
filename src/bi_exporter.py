"""
Power BI Star-Schema View Builder & Data Exporter for DXB AeroSchedule Engine.

Creates analytical SQL views from sql/bi_views.sql, prints an Executive Fleet
Utilization KPI summary, and exports clean star-schema CSV tables into
powerbi/data/ for instant Power BI Desktop modeling.
"""

import sqlite3
import pandas as pd
from tabulate import tabulate
from src import config


def build_and_export_bi_views() -> None:
    """Create SQL BI views and export star-schema datasets for Power BI."""
    conn = sqlite3.connect(config.DB_PATH)
    try:
        views_sql = (config.SQL_DIR / "bi_views.sql").read_text(encoding="utf-8")
        conn.executescript(views_sql)
        conn.commit()

        pbi_data_dir = config.BASE_DIR / "powerbi" / "data"
        pbi_data_dir.mkdir(parents=True, exist_ok=True)

        export_targets = {
            "Fact_Flight_Legs": "SELECT * FROM vw_bi_fact_flight_legs;",
            "Fact_Tail_Utilization": "SELECT * FROM vw_bi_fact_tail_utilization;",
            "Fact_Slot_Governance": "SELECT * FROM vw_bi_fact_slot_governance;",
            "Dim_Aircraft": "SELECT * FROM dim_aircraft;",
            "Dim_Airports": "SELECT * FROM dim_airports;",
        }

        exported_frames: dict[str, pd.DataFrame] = {}
        for name, sql in export_targets.items():
            df = pd.read_sql_query(sql, conn)
            df.to_csv(pbi_data_dir / f"{name}.csv", index=False)
            exported_frames[name] = df

        print("\n=== EXECUTIVE DAILY FLEET UTILIZATION & CAPACITY KPI SUMMARY ===")
        print(
            tabulate(
                exported_frames["Fact_Tail_Utilization"],
                headers="keys",
                tablefmt="github",
                showindex=False,
            )
        )
        print(f"\nPower BI Star-Schema Tables Exported to: {pbi_data_dir}")
        for tbl_name, frame in exported_frames.items():
            print(f"  * {tbl_name}.csv ({len(frame)} rows)")
    finally:
        conn.close()


if __name__ == "__main__":
    build_and_export_bi_views()
