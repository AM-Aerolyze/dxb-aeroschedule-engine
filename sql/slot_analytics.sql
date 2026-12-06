-- ============================================================================
-- DXB AeroSchedule Engine - IATA 80/20 Airport Slot Governance Analytics
-- Evaluates Level 3 coordinated slot utilization, historic rights safety margin,
-- and SCR (Slot Clearance Request) action triggers.
-- ============================================================================

SELECT
    s.slot_series_id,
    s.airport_iata,
    a.airport_name,
    a.slot_level,
    s.flight_number,
    s.movement_type,
    s.slot_time_utc,
    s.allocated_slots,
    s.operated_slots,
    s.canceled_slots,
    ROUND((CAST(s.operated_slots AS REAL) / s.allocated_slots) * 100.0, 2) AS utilization_pct,
    -- Minimum slots required to satisfy 80% IATA historic threshold
    CAST(CEIL(s.allocated_slots * 0.80) AS INTEGER) AS min_required_for_80pct,
    -- Remaining cancellation allowance before losing historic rights
    (s.operated_slots - CAST(CEIL(s.allocated_slots * 0.80) AS INTEGER)) AS safety_margin_flights,
    CASE
        WHEN (CAST(s.operated_slots AS REAL) / s.allocated_slots) * 100.0 < 80.0
            THEN 'CRITICAL - HISTORIC LOSS RISK'
        WHEN (CAST(s.operated_slots AS REAL) / s.allocated_slots) * 100.0 < 83.5
            THEN 'WARNING - MONITOR / SCR REVIEW'
        ELSE 'HEALTHY - HISTORIC PROTECTED'
    END AS governance_status
FROM fact_slot_series s
JOIN dim_airports a ON s.airport_iata = a.iata_code
ORDER BY utilization_pct ASC;
