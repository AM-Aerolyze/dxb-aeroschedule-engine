-- ============================================================================
-- DXB AeroSchedule Engine v2: IATA WASG Chapter 9 Slot Performance Monitoring
-- Decouples Off-Slot Misuse Risk from 80/20 Historic Cancellation Risk
-- ============================================================================

CREATE TABLE IF NOT EXISTS fact_slot_actuals_log (
    log_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    slot_series_id      TEXT NOT NULL,
    flight_number       TEXT NOT NULL,
    airport_iata        TEXT NOT NULL,
    movement_type       TEXT CHECK(movement_type IN ('ARR', 'DEP')),
    op_date             TEXT NOT NULL,
    allocated_slot_utc  TEXT NOT NULL, -- SAL Time (HH:MM)
    actual_block_utc    TEXT NOT NULL, -- AOBT / AIBT Time (HH:MM)
    drift_minutes       INTEGER NOT NULL, -- Signed: Actual - Allocated
    tolerance_band_mins INTEGER DEFAULT 15,
    is_off_slot         INTEGER NOT NULL, -- 1 if ABS(drift_minutes) > tolerance
    delay_code_iata     TEXT
);

DROP VIEW IF EXISTS vw_bi_fact_spm_drift;

CREATE VIEW vw_bi_fact_spm_drift AS
SELECT 
    slot_series_id,
    flight_number,
    airport_iata,
    movement_type,
    COUNT(*) AS monitored_operations,
    SUM(CASE WHEN is_off_slot = 0 THEN 1 ELSE 0 END) AS on_slot_ops,
    SUM(CASE WHEN is_off_slot = 1 THEN 1 ELSE 0 END) AS off_slot_ops,
    ROUND(100.0 * SUM(CASE WHEN is_off_slot = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS off_slot_rate_pct,
    ROUND(AVG(drift_minutes), 1) AS mean_signed_bias_mins,
    ROUND(AVG(ABS(drift_minutes)), 1) AS mean_abs_drift_mins,
    SUM(CASE WHEN drift_minutes < -15 THEN 1 ELSE 0 END) AS early_breaches,
    SUM(CASE WHEN drift_minutes > 15 THEN 1 ELSE 0 END) AS late_breaches,
    CASE 
        WHEN (100.0 * SUM(CASE WHEN is_off_slot = 1 THEN 1 ELSE 0 END) / COUNT(*)) >= 30.0 
             AND ABS(AVG(drift_minutes)) >= 12.0 
            THEN 'CRITICAL - CHRONIC OFF-SLOT MISUSE (WASG CH.9)'
        WHEN (100.0 * SUM(CASE WHEN is_off_slot = 1 THEN 1 ELSE 0 END) / COUNT(*)) >= 20.0 
            THEN 'WARNING - TOLERANCE BAND DRIFT'
        ELSE 'COMPLIANT - WITHIN SAL TOLERANCE'
    END AS spm_compliance_status
FROM fact_slot_actuals_log
GROUP BY slot_series_id, flight_number, airport_iata, movement_type;
