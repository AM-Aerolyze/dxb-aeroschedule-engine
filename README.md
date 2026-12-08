# DXB AeroSchedule Engine

**End-to-End Airline Passenger & Cargo Schedules Planning, Rotation Optimization, Slot Governance & IATA SSIM Publication Suite**

[![Python 3.12+](https://shields.io)](https://python.org)
[![SQLite / SQL](https://shields.io)](https://sqlite.org)
[![Power BI](https://shields.io)](https://microsoft.com)
[![IATA Standards](https://shields.io)](https://iata.org)

> **Live Interactive Operations Command Center:** [Click Here to Launch Live Dashboard](am-aerolyze.github.io/dxb-aeroschedule-engine/output/DXB_AeroSchedule_Dashboard.html so it reads:
https:// + am-aerolyze.github.io/dxb-aeroschedule-engine/output/DXB_AeroSchedule_Dashboard.html)

---

## 1. Executive Summary
**DXB AeroSchedule Engine** is an enterprise-grade airline schedules planning and operations research simulation modeled around a high-frequency Dubai (`DXB`) narrowbody passenger and freighter hub. Built with **Python, SQL, and Power BI**, the system automates the complete lifecycle of an airline Operating Plan—from draft schedule construction and rotation auditing to tactical disruption recovery, Level 3 airport slot governance, and fixed-width **IATA SSIM Chapter 7** downstream publication.

### Core Capabilities Aligned with Airline Schedules Planning
1. **Relational Corporate Schedules Repository (`SQL`):** Normalized star/snowflake schema (`dim_aircraft`, `dim_airports`, `fact_schedules`, `fact_slot_series`, `fact_validation_logs`) governing Boeing 737-800 (`B738`), 737 MAX 8 (`B38M`), and 737-800BCF Freighter (`B73F`) operations.
2. **Aircraft Rotation & Ground-Time Viability Engine (`Python + SQL`):** Audits passenger (`J`) and cargo (`F`) tail routings against station/aircraft Minimum Ground Time (MGT: 45m PAX vs. 90m Freighter ULD handling), tail spatial continuity, airport night curfews/NOTAMs, and daily block-hour utilization limits.
3. **Tactical Disruption & Cascade Recovery Solver (`Python`):** Resolves operational bottlenecks through deterministic retiming, hub turnaround cascade smoothing, and cross-tail aircraft swaps—promoting validated rotations from `DRAFT` to `APPROVED`.
4. **IATA 80/20 Airport Slot Governance & SCR Generator (`SQL + Python`):** Monitors seasonal slot utilization against the IATA Worldwide Airport Slot Guidelines (WASG) 80% historic precedence threshold and generates formatted **IATA Chapter 6 SCR (Slot Clearance Request)** teletype messages.
5. **IATA SSIM Chapter 7 Publisher (`Python`):** Exports and validates strict 200-character ASCII distribution files (`Record Types 1, 2, 3, and 5`) for downstream GDS, airport, and interline systems.
6. **Executive Power BI Star-Schema Layer (`SQL Views + Power BI`):** Generates analytical views (`vw_bi_fact_flight_legs`, `vw_bi_fact_tail_utilization`, `vw_bi_fact_slot_governance`) for C-suite fleet utilization and slot-risk visualization.
7. **IATA WASG Chapter 9 Slot Performance Monitoring (SPM) (`SQL + Python`):** Decouples **80/20 Historic Precedence cancellation exposure** (`vw_bi_fact_slot_governance`) from **±15m SAL off-slot tolerance drift** (`vw_bi_fact_spm_drift`), flagging chronic arrival/departure bias (e.g., `SLOT-DXB-101D` at +19.5m morning-wave drift) separately from series cancellation counts.

---

## 2. System Architecture

```text
+-------------------------------------------------------------------------+

|                 1. RELATIONAL CORPORATE SCHEDULES REPOSITORY            |
|  sql/schema.sql & src/db_builder.py -> data/dxb_schedules.db (SQLite)   |
|  [dim_aircraft]  [dim_airports]  [fact_schedules]  [fact_slot_series]   |
+------------------------------------+------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+

|               2. ROTATION VIABILITY & TACTICAL OPTIMIZER                |
|  src/rotation_validator.py  ---> Audits MGT, Continuity, Curfews, Caps  |
|  src/schedule_optimizer.py  ---> Resolves Cascades & Promotes APPROVED  |
+------------------------------------+------------------------------------+
                                     |
                 +-------------------+-------------------+
                 v                                       v
+---------------------------------+     +---------------------------------+

|  3. SLOT GOVERNANCE & IATA SCR  |     |  4. IATA SSIM CH.7 PUBLISHER    |
|  sql/slot_analytics.sql         |     |  src/ssim_engine.py             |
|  src/slot_monitor.py            |     |  -> output/ssim/FZ_W26_*.ssim   |
|  src/spm_monitor.py (Ch.9 SPM)  |     |  -> Verified 200-char ASCII     |
+---------------------------------+     +---------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+

|                 5. EXECUTIVE POWER BI ANALYTICS LAYER                   |
|  sql/bi_views.sql & src/bi_exporter.py -> powerbi/data/*.csv            |
|  [Fact_Flight_Legs]   [Fact_Tail_Utilization]   [Fact_Slot_Governance]  |
+-------------------------------------------------------------------------+
```

---

## 3. Repository Structure

```text
dxb-aeroschedule-engine/
├── run_pipeline.py                           # One-command master end-to-end orchestrator
├── requirements.txt                          # Reproducible Python dependencies
├── README.md                                 # Executive documentation & Power BI blueprint
├── DXB_AeroSchedule_Executive_BI_Report.docx # Executive Operations Analytical Report
├── sql/
│   ├── schema.sql                            # Corporate Schedules Repository DDL
│   ├── slot_analytics.sql                    # IATA 80/20 slot compliance & buffer query
│   ├── v2_spm_slot_monitoring.sql            # IATA WASG Ch.9 off-slot tolerance drift view
│   └── bi_views.sql                          # Star-schema views for Power BI reporting
├── src/
│   ├── config.py                             # Fleet specs, MGT buffers, curfews & thresholds
│   ├── db_builder.py                           # Database initializer & synthetic schedule seeder
│   ├── rotation_validator.py                 # Tail continuity, MGT & curfew audit engine
│   ├── schedule_optimizer.py                 # Tactical retime, tail-swap & cascade solver
│   ├── slot_monitor.py                       # 80/20 slot monitor & IATA SCR teletype builder
│   ├── spm_monitor.py                        # Post-ops ±15m SAL tolerance drift & bias auditor
│   ├── ssim_engine.py                        # Fixed-width 200-char IATA SSIM Ch.7 publisher
│   └── bi_exporter.py                        # Star-schema CSV exporter for Power BI Desktop
├── output/
│   ├── DXB_AeroSchedule_Dashboard.html       # Live Interactive Operations Command Center
│   └── ssim/                                 # Published IATA SSIM (.ssim) distribution files
└── powerbi/
    └── data/                                 # Clean Star-Schema CSV tables for Power BI
```

---

## 4. Quickstart Execution

```bash
# 1. Create and activate virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1      # Windows PowerShell
# source venv/bin/activate       # macOS / Linux

# 2. Install dependencies
python -m pip install -r requirements.txt

# 3. Run the complete end-to-end schedules planning pipeline
python run_pipeline.py
```

---

## 5. Key Operational Results (Simulated W26 Schedule)

| Tail | Aircraft | Role | Daily Sectors | Daily Block Hrs | Utilization % | Daily Offered Capacity |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| **A6-SIM1** | B738 | PAX (`J`) | 4 | 8.75 hrs | 60.3% | 696 Seats / 10.0t Belly |
| **A6-SIM2** | B38M | PAX (`J`) | 2 | 3.50 hrs | 23.3% | 332 Seats / 5.6t Belly |
| **A6-SIM3** | B38M | PAX (`J`) | 5 | 10.67 hrs | 71.1% | 830 Seats / 14.0t Belly |
| **A6-SIMF** | B73F | CARGO (`F`) | 3 | 11.67 hrs | 86.4% | 71.7 Tonnes Main-Deck Cargo |

### Automated Conflicts Detected & Resolved
* **MGT Turnaround Recovery (`FZ102` at AMM & `FZ902` at NBO):** Shifted departure timings (+15m for PAX `B738`, +35m cascading `FZ902 -> FZ903` for Freighter `B73F`) to satisfy 45m passenger and 90m ULD cargo turnaround minimums.
* **Tail-Swap & Hub Turnaround Cascade (`FZ203/FZ204` -> `FZ301/FZ302`):** Eliminated a spatial discontinuity (`KWI -> DOH`) via cross-tail reassignment onto `A6-SIM3` and automatically smoothed the resulting DXB hub turnaround (+45m cascade) to achieve **100% rotation viability (14/14 sectors)**.
* **Curfew & Slot Governance (`FZ412` at IST & `FZ201` at KWI):** Shifted `FZ412` (+90m) to clear the `01:00–03:30Z` runway closure window, generated an automated **IATA Chapter 6 SCR (`C`/`R`)** slot clearance request, and locked `SLOT-KWI-201A` (82.50%, +2 flight safety margin) against discretionary cancellation.
* **WASG Chapter 9 Slot Performance Monitoring (`SLOT-DXB-101D`):** Decoupled ±15m SAL tolerance drift from 80/20 historic cancellation tracking, isolating a `+19.5m` morning-wave departure bias on `FZ101` (despite 94% series utilization) for proactive schedule buffer adjustment.

---

## 6. Power BI Desktop Dashboard Blueprint
To launch the visual executive dashboard in **Power BI Desktop**:
1. Open **Power BI Desktop** -> **Get Data** -> **Text/CSV** and load all star-schema tables from `powerbi/data/` (including `fact_spm_drift.csv` for v2 Chapter 9 SPM drift).
2. Verify relationships in **Model View**:
   * `Dim_Aircraft[tail_number]` (`1`) -> (`*`) `Fact_Flight_Legs[tail_number]`
   * `Dim_Airports[iata_code]` (`1`) -> (`*`) `Fact_Slot_Governance[airport_iata]`
   * `Fact_Slot_Governance[slot_series_id]` (`1`) -> (`1`) `Fact_SPM_Drift[slot_series_id]`

## DAX
Total Daily Block Hours = SUM(Fact_Flight_Legs[block_hours])
Fleet Utilization % = DIVIDE(SUM(Fact_Tail_Utilization[daily_block_hours]), SUM(Fact_Tail_Utilization[max_daily_block_hrs]), 0)
Slot Historic Compliance % = AVERAGE(Fact_Slot_Governance[utilization_pct])
At-Risk Slot Series = CALCULATE(COUNTROWS(Fact_Slot_Governance), Fact_Slot_Governance[utilization_pct] < 83.5)
Chronic Off-Slot Series = CALCULATE(COUNTROWS(Fact_SPM_Drift), Fact_SPM_Drift[off_slot_rate_pct] >= 30.0)

Recommended 4-Quadrant Layout:
	• Top KPI Banner: Total Approved Sectors (14), Daily Block Hours (34.59h), Fleet Utilization (60.3%), At-Risk Slot Series (2), Chronic Off-Slot Series (1).
	• Top-Left Visual: Clustered Bar Chart — Daily Block Hours vs. Max Fleet Cap by Tail & Product Segment (PAX vs. Cargo).
	• Top-Right Visual: Gauge / Conditional Table — IATA 80/20 Slot Utilization & Chapter 9 ±15m SAL Drift Matrix by Airport.
	• Bottom Visual: Gantt / Matrix Timeline — Approved DXB Hub Wave & Freighter Rotation Schedule (UTC).


## 7. Information Security (ISR) & Data Governance Disclaimer

All carrier identifiers, tail registrations (A6-SIM*), flight schedules, slot allocations, and operational parameters in this repository are 100% synthetic datasets engineered solely for operations research, technical demonstration, and portfolio purposes. No proprietary airline schedules, passenger records, or confidential commercial data were used.

Author: Muhammad Asgher | Aviation Operations & Data Analytics Specialist
