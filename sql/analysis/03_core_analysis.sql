-- ============================================================
-- analysis/03_core_analysis.sql
-- ER Wait Time — Core Analytical Queries
-- Demonstrates: CTEs, window functions, subqueries,
-- conditional aggregation, percentiles, moving averages
-- ============================================================


-- ════════════════════════════════════════════════════════════
-- SECTION 1: OPERATIONAL KPIs
-- ════════════════════════════════════════════════════════════

-- 1A. Overall ER performance dashboard
SELECT
    COUNT(*)                                                    AS total_visits,
    ROUND(AVG(door_to_doc_min), 1)                              AS avg_door_to_doc_min,
    ROUND(AVG(total_los_min) / 60.0, 2)                         AS avg_los_hr,
    ROUND(100.0 * SUM(lwbs_flag)       / COUNT(*), 2)           AS lwbs_rate_pct,
    ROUND(100.0 * SUM(admit_flag)      / COUNT(*), 2)           AS admit_rate_pct,
    ROUND(100.0 * SUM(return_visit_72h)/ COUNT(*), 2)           AS return_72h_rate_pct,
    ROUND(100.0 * SUM(left_ama)        / COUNT(*), 2)           AS ama_rate_pct,
    -- Benchmark compliance: % of ESI 1-2 seen within target time
    ROUND(100.0 * SUM(
        CASE WHEN esi_level IN (1,2) AND door_to_doc_min <= 15 THEN 1 ELSE 0 END
    ) / NULLIF(SUM(CASE WHEN esi_level IN (1,2) THEN 1 ELSE 0 END), 0), 1)
                                                                AS critical_on_time_pct
FROM visits;


-- 1B. ESI-level compliance vs ACEP benchmarks
SELECT
    esi_level,
    CASE esi_level
        WHEN 1 THEN 'Resuscitation (immediate)'
        WHEN 2 THEN 'Emergent (< 15 min)'
        WHEN 3 THEN 'Urgent (< 30 min)'
        WHEN 4 THEN 'Less Urgent (< 60 min)'
        WHEN 5 THEN 'Non-Urgent (< 120 min)'
    END                                                         AS esi_description,
    COUNT(*)                                                    AS total_visits,
    COUNT(door_to_doc_min)                                      AS seen_by_doc,
    ROUND(AVG(door_to_doc_min), 1)                              AS avg_wait_min,
    ROUND(MIN(door_to_doc_min), 1)                              AS min_wait_min,
    ROUND(MAX(door_to_doc_min), 1)                              AS max_wait_min,
    CASE esi_level
        WHEN 1 THEN 0
        WHEN 2 THEN 15
        WHEN 3 THEN 30
        WHEN 4 THEN 60
        ELSE 120
    END                                                         AS acep_target_min,
    ROUND(100.0 * SUM(
        CASE WHEN door_to_doc_min <= (
            CASE esi_level WHEN 1 THEN 0 WHEN 2 THEN 15
                           WHEN 3 THEN 30 WHEN 4 THEN 60 ELSE 120 END
        ) THEN 1 ELSE 0 END
    ) / NULLIF(COUNT(door_to_doc_min), 0), 1)                   AS pct_meeting_benchmark
FROM visits
GROUP BY esi_level
ORDER BY esi_level;


-- ════════════════════════════════════════════════════════════
-- SECTION 2: WINDOW FUNCTIONS & RANKING
-- ════════════════════════════════════════════════════════════

-- 2A. Hospital ranking with percentile + gap to best performer
WITH hospital_metrics AS (
    SELECT
        hospital,
        COUNT(*)                                    AS total_visits,
        ROUND(AVG(door_to_doc_min), 1)              AS avg_wait_min,
        ROUND(AVG(total_los_min) / 60.0, 2)         AS avg_los_hr,
        ROUND(100.0 * SUM(lwbs_flag) / COUNT(*), 2) AS lwbs_pct,
        ROUND(AVG(o.patient_satisfaction), 2)        AS avg_satisfaction
    FROM visits v
    JOIN outcomes o ON v.visit_id = o.visit_id
    GROUP BY hospital
)
SELECT
    hospital,
    total_visits,
    avg_wait_min,
    avg_los_hr,
    lwbs_pct,
    avg_satisfaction,
    RANK()  OVER (ORDER BY avg_wait_min ASC)            AS wait_rank,
    RANK()  OVER (ORDER BY lwbs_pct    ASC)             AS lwbs_rank,
    RANK()  OVER (ORDER BY avg_satisfaction DESC)       AS satisfaction_rank,
    ROUND(avg_wait_min - MIN(avg_wait_min) OVER (), 1)  AS gap_to_best_wait_min
FROM hospital_metrics
ORDER BY avg_wait_min;


-- 2B. Day-of-year 7-day rolling average wait time (trend analysis)
WITH daily_waits AS (
    SELECT
        arrival_day,
        COUNT(*)                            AS visits,
        ROUND(AVG(door_to_doc_min), 1)      AS avg_wait_min,
        ROUND(AVG(total_los_min)/60.0, 2)   AS avg_los_hr,
        SUM(lwbs_flag)                      AS lwbs_count
    FROM visits
    GROUP BY arrival_day
)
SELECT
    arrival_day,
    visits,
    avg_wait_min,
    avg_los_hr,
    lwbs_count,
    ROUND(AVG(avg_wait_min) OVER (
        ORDER BY arrival_day
        ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    ), 1)                                   AS rolling_7d_avg_wait,
    ROUND(AVG(visits) OVER (
        ORDER BY arrival_day
        ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    ), 0)                                   AS rolling_7d_avg_volume
FROM daily_waits
ORDER BY arrival_day;


-- 2C. Patient visit frequency segmentation (return visitor analysis)
WITH visit_counts AS (
    SELECT
        patient_id,
        COUNT(*) AS total_visits,
        ROUND(AVG(door_to_doc_min), 1) AS avg_wait_experienced,
        SUM(return_visit_72h) AS rapid_returns,
        SUM(left_ama) AS ama_count
    FROM visits
    GROUP BY patient_id
),
segmented AS (
    SELECT *,
        CASE
            WHEN total_visits = 1 THEN 'One-Time'
            WHEN total_visits BETWEEN 2 AND 3 THEN 'Occasional (2-3x)'
            WHEN total_visits BETWEEN 4 AND 6 THEN 'Frequent (4-6x)'
            ELSE 'Super-Utilizer (7+)'
        END AS visit_segment,
        NTILE(4) OVER (ORDER BY total_visits DESC) AS utilization_quartile
    FROM visit_counts
)
SELECT
    visit_segment,
    COUNT(*)                                    AS patient_count,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_patients,
    ROUND(AVG(total_visits), 1)                 AS avg_visits,
    ROUND(AVG(avg_wait_experienced), 1)         AS avg_wait_min,
    SUM(rapid_returns)                          AS total_rapid_returns,
    SUM(ama_count)                              AS total_ama_events,
    ROUND(100.0 * SUM(ama_count) /
          SUM(total_visits), 2)                 AS ama_rate_pct
FROM segmented
GROUP BY visit_segment
ORDER BY AVG(total_visits) DESC;


-- ════════════════════════════════════════════════════════════
-- SECTION 3: STAFFING & CAPACITY ANALYSIS
-- ════════════════════════════════════════════════════════════

-- 3A. Staffing vs wait time correlation by shift
SELECT
    v.shift,
    v.hospital,
    ROUND(AVG(ss.physicians_on), 1)             AS avg_physicians,
    ROUND(AVG(ss.nurses_on), 1)                 AS avg_nurses,
    COUNT(v.visit_id)                           AS visit_volume,
    ROUND(AVG(v.door_to_doc_min), 1)            AS avg_wait_min,
    ROUND(AVG(v.total_los_min) / 60.0, 2)       AS avg_los_hr,
    ROUND(100.0 * SUM(v.lwbs_flag) / COUNT(*), 2) AS lwbs_pct,
    -- Patients per physician (workload proxy)
    ROUND(1.0 * COUNT(v.visit_id) / (SUM(ss.physicians_on) / COUNT(DISTINCT ss.shift_id)), 1)
                                                AS visits_per_physician
FROM visits v
LEFT JOIN staff_shifts ss
    ON v.hospital = ss.hospital
    AND v.arrival_day = ss.day
    AND v.shift = ss.shift
GROUP BY v.shift, v.hospital
ORDER BY v.hospital, v.shift;


-- 3B. Overcrowding detection: shifts where LWBS > 3% or wait > 60 min
WITH shift_performance AS (
    SELECT
        v.hospital,
        v.shift,
        v.arrival_day,
        COUNT(*)                                        AS visits,
        ROUND(AVG(v.door_to_doc_min), 1)               AS avg_wait_min,
        ROUND(100.0 * SUM(v.lwbs_flag) / COUNT(*), 2)  AS lwbs_pct,
        ss.physicians_on,
        ss.nurses_on
    FROM visits v
    LEFT JOIN staff_shifts ss
        ON v.hospital = ss.hospital
        AND v.arrival_day = ss.day
        AND v.shift = ss.shift
    GROUP BY v.hospital, v.shift, v.arrival_day, ss.physicians_on, ss.nurses_on
)
SELECT
    hospital,
    shift,
    COUNT(*)                            AS total_shifts,
    SUM(CASE WHEN lwbs_pct > 3 OR avg_wait_min > 60 THEN 1 ELSE 0 END)
                                        AS overcrowded_shifts,
    ROUND(100.0 * SUM(CASE WHEN lwbs_pct > 3 OR avg_wait_min > 60 THEN 1 ELSE 0 END)
          / COUNT(*), 1)               AS overcrowding_rate_pct,
    ROUND(AVG(avg_wait_min), 1)        AS avg_wait_across_shifts,
    ROUND(AVG(physicians_on), 1)       AS avg_physicians
FROM shift_performance
GROUP BY hospital, shift
ORDER BY overcrowding_rate_pct DESC;


-- ════════════════════════════════════════════════════════════
-- SECTION 4: EQUITY ANALYSIS
-- ════════════════════════════════════════════════════════════

-- 4A. Wait time and outcomes by insurance type
SELECT
    p.insurance,
    COUNT(*)                                            AS total_visits,
    ROUND(AVG(v.door_to_doc_min), 1)                    AS avg_wait_min,
    ROUND(AVG(v.total_los_min) / 60.0, 2)               AS avg_los_hr,
    ROUND(100.0 * SUM(v.lwbs_flag) / COUNT(*), 2)       AS lwbs_pct,
    ROUND(100.0 * SUM(v.admit_flag) / COUNT(*), 2)      AS admit_pct,
    ROUND(AVG(o.patient_satisfaction), 2)               AS avg_satisfaction,
    ROUND(100.0 * SUM(o.readmit_30d) / COUNT(*), 2)     AS readmit_30d_pct,
    -- Relative wait vs Private insurance baseline
    ROUND(AVG(v.door_to_doc_min) /
          AVG(AVG(v.door_to_doc_min)) FILTER (WHERE p.insurance = 'Private')
          OVER (), 2)                                   AS wait_ratio_vs_private
FROM visits v
JOIN patients p ON v.patient_id = p.patient_id
JOIN outcomes o ON v.visit_id   = o.visit_id
GROUP BY p.insurance
ORDER BY avg_wait_min DESC;


-- 4B. ESI severity by age group (are elderly patients appropriately triaged?)
SELECT
    p.age_group,
    COUNT(*)                                            AS total_visits,
    ROUND(AVG(v.esi_level), 2)                          AS avg_esi_level,
    ROUND(AVG(v.door_to_doc_min), 1)                    AS avg_wait_min,
    ROUND(AVG(v.total_los_min) / 60.0, 2)               AS avg_los_hr,
    ROUND(100.0 * SUM(v.admit_flag) / COUNT(*), 2)      AS admit_pct,
    ROUND(100.0 * SUM(CASE WHEN v.esi_level <= 2 THEN 1 ELSE 0 END)
          / COUNT(*), 1)                                AS pct_high_acuity,
    ROUND(AVG(o.readmit_30d) * 100, 2)                  AS readmit_30d_pct
FROM visits v
JOIN patients p ON v.patient_id = p.patient_id
JOIN outcomes o ON v.visit_id   = o.visit_id
GROUP BY p.age_group
ORDER BY AVG(p.age);


-- ════════════════════════════════════════════════════════════
-- SECTION 5: ADVANCED — COMPOSITE RISK & COHORT ANALYSIS
-- ════════════════════════════════════════════════════════════

-- 5A. High-risk visit identification (composite score in SQL)
WITH scored AS (
    SELECT
        v.visit_id,
        v.hospital,
        v.chief_complaint,
        v.esi_level,
        v.door_to_doc_min,
        v.total_los_min,
        p.age,
        p.insurance,
        o.readmit_30d,
        o.patient_satisfaction,
        -- Composite risk score (pure SQL, no Python needed)
        (CASE WHEN v.esi_level <= 2            THEN 25 ELSE 0 END)
      + (CASE WHEN v.return_visit_72h = 1      THEN 20 ELSE 0 END)
      + (CASE WHEN p.age >= 75                 THEN 15 ELSE 0 END)
      + (CASE WHEN p.insurance = 'Self-Pay'    THEN 10 ELSE 0 END)
      + (CASE WHEN v.door_to_doc_min > 60      THEN 10 ELSE 0 END)
      + (CASE WHEN v.admit_flag = 1            THEN 15 ELSE 0 END)
      + (CASE WHEN v.left_ama = 1              THEN 20 ELSE 0 END)   AS risk_score
    FROM visits v
    JOIN patients p ON v.patient_id = p.patient_id
    JOIN outcomes o ON v.visit_id   = o.visit_id
    WHERE v.lwbs_flag = 0
)
SELECT
    visit_id,
    hospital,
    chief_complaint,
    esi_level,
    ROUND(door_to_doc_min, 0)   AS wait_min,
    age,
    insurance,
    readmit_30d,
    patient_satisfaction,
    risk_score,
    CASE
        WHEN risk_score >= 60 THEN 'Critical'
        WHEN risk_score >= 40 THEN 'High'
        WHEN risk_score >= 20 THEN 'Moderate'
        ELSE                       'Low'
    END                         AS risk_tier,
    PERCENT_RANK() OVER (ORDER BY risk_score) AS risk_percentile
FROM scored
ORDER BY risk_score DESC
LIMIT 100;


-- 5B. Chief complaint throughput benchmarking
SELECT
    chief_complaint,
    COUNT(*)                                            AS total_visits,
    ROUND(AVG(esi_level), 2)                            AS avg_esi,
    ROUND(AVG(door_to_doc_min), 1)                      AS avg_door_to_doc_min,
    ROUND(AVG(total_los_min) / 60.0, 2)                 AS avg_los_hr,
    ROUND(100.0 * SUM(admit_flag) / COUNT(*), 1)        AS admit_pct,
    ROUND(100.0 * SUM(lwbs_flag) / COUNT(*), 2)         AS lwbs_pct,
    -- Throughput: visits that resolve within 2 hours
    ROUND(100.0 * SUM(
        CASE WHEN total_los_min <= 120 AND disposition = 'Discharged' THEN 1 ELSE 0 END
    ) / COUNT(*), 1)                                    AS fast_track_eligible_pct,
    RANK() OVER (ORDER BY AVG(total_los_min) DESC)      AS complexity_rank
FROM visits
GROUP BY chief_complaint
ORDER BY avg_los_hr DESC;
