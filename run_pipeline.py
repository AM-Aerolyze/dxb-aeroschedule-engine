"""
Master End-to-End Pipeline Orchestrator for DXB AeroSchedule Engine.

Executes the complete Airline Schedules Planning workflow in sequence:
1. Build SQL Corporate Schedules Repository & seed synthetic PAX/Cargo schedules
2. Audit draft rotations for MGT, tail continuity, curfews, and block-hour caps
3. Execute tactical schedule recovery (retimes, tail-swaps, cargo cascades) & approve
4. Audit IATA 80/20 airport slot governance & generate SCR teletype messages
5. Publish & validate fixed-width 200-char IATA SSIM Chapter 7 schedule file
6. Generate SQL views & export Power BI Star-Schema datasets
7. Generate self-contained Interactive HTML Operations Command Center
"""

from src.bi_exporter import build_and_export_bi_views
from src.dashboard import generate_html_dashboard
from src.db_builder import build_database
from src.rotation_validator import run_validation
from src.schedule_optimizer import run_optimization_pipeline
from src.slot_monitor import run_slot_governance
from src.ssim_engine import run_ssim_publication


def main() -> None:
    """Run all 7 stages of the DXB AeroSchedule Engine."""
    print("=================================================================")
    print("  DXB AEROSCHEDULE ENGINE - END-TO-END SCHEDULES PLANNING SUITE  ")
    print("=================================================================")

    build_database()
    run_validation()
    run_optimization_pipeline()
    run_slot_governance()
    run_ssim_publication()
    build_and_export_bi_views()
    generate_html_dashboard(open_browser=False)

    print("\n=================================================================")
    print("  PIPELINE COMPLETE: SSIM, POWER BI DATA & DASHBOARD READY       ")
    print("=================================================================")


if __name__ == "__main__":
    main()
