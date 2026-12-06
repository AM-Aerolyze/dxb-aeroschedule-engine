-- ============================================================================
-- DXB AeroSchedule Engine - Power BI Star-Schema Analytical Views
-- Provides clean Fact & Dimension views for Executive Schedules Planning KPIs
-- ============================================================================

DROP VIEW IF EXISTS vw_bi_fact_flight_legs;
DROP VIEW IF EXISTS vw_bi_fact_tail_utilization;
DROP VIEW IF EXISTS vw_bi_fact_slot_governance;

-- 1. Star-Schema Fact View: Approved Passenger & Cargo Flight Legs
CREATE VIEW vw_bi_fact_flight_legs AS
SELECT
    s.schedule_id,
    s.carrier_code,
    s.flight_number,
    s.service_type,
    CASE WHEN s.service_type = 'J' THEN 'Passenger' ELSE 'Cargo Freighter' END AS product_segment,
    s.tail_number,
    a.aircraft_type,
    s.origin_iata,
    orig.airport_name AS origin_airport,
    s.dest_iata,
    dest.airport_name AS dest_airport,
    s.origin_iata || '-' || s.dest_iata AS sector_pair,
    s.dep_date,
    s.dep_time_utc,
    s.arr_date,
    s.arr_time_utc,
    s.block_mins,
    ROUND(s.block_mins / 60.0, 2) AS block_hours,
    a.seat_capacity AS offered_seats,
    a.cargo_tonnes AS offered_cargo_tonnes,
    s.operating_days,
    s.schedule_status
FROM fact_schedules s
JOIN dim_aircraft a ON s.tail_number = a.tail_number
JOIN dim_airports orig ON s.origin_iata = orig.iata_code
JOIN dim_airports dest ON s.dest_iata = dest.iata_code;

-- 2. Star-Schema Fact View: Daily Fleet Utilization & Capacity Summary
CREATE VIEW vw_bi_fact_tail_utilization AS
SELECT
    a.tail_number,
    a.aircraft_type,
    a.service_role,
    COUNT(s.schedule_id) AS daily_sectors,
    COALESCE(SUM(s.block_mins), 0) AS total_block_mins,
    ROUND(COALESCE(SUM(s.block_mins), 0) / 60.0, 2) AS daily_block_hours,
    a.max_daily_block_hrs,
    ROUND((COALESCE(SUM(s.block_mins), 0) / 60.0 / a.max_daily_block_hrs) * 100.0, 1) AS utilization_efficiency_pct,
    COALESCE(SUM(a.seat_capacity), 0) AS total_daily_seats,
    ROUND(COALESCE(SUM(a.cargo_tonnes), 0), 1) AS total_daily_cargo_tonnes
FROM dim_aircraft a
LEFT JOIN fact_schedules s
    ON a.tail_number = s.tail_number AND s.schedule_status = 'APPROVED'
GROUP BY a.tail_number, a.aircraft_type, a.service_role, a.max_daily_block_hrs;

-- 3. Star-Schema Fact View: Airport Slot 80/20 Historic Rights Compliance
CREATE VIEW vw_bi_fact_slot_governance AS
SELECT
    s.slot_series_id,
    s.airport_iata,
    a.airport_name,
    a.slot_level,
    s.flight_number,
    s.movement_type,
    s.slot_time_utc,
    s.season_code,
    s.allocated_slots,
    s.operated_slots,
    s.canceled_slots,
    ROUND((CAST(s.operated_slots AS REAL) / s.allocated_slots) * 100.0, 2) AS utilization_pct,
    CAST(CEIL(s.allocated_slots * 0.80) AS INTEGER) AS min_required_slots,
    (s.operated_slots - CAST(CEIL(s.allocated_slots * 0.80) AS INTEGER)) AS safety_margin_flights,
    CASE
        WHEN (CAST(s.operated_slots AS REAL) / s.allocated_slots) * 100.0 < 80.0
            THEN 'CRITICAL - HISTORIC LOSS RISK'
        WHEN (CAST(s.operated_slots AS REAL) / s.allocated_slots) * 100.0 < 83.5
            THEN 'WARNING - SCR REVIEW'
        ELSE 'HEALTHY - PROTECTED'
    END AS compliance_status
FROM fact_slot_series s
JOIN dim_airports a ON s.airport_iata = a.iata_code;
