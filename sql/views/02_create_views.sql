-- ============================================================
-- views/02_create_views.sql
-- Analytical views — reusable query layers
-- ============================================================

-- ── View 1: Full visit summary (joins all 4 tables) ───────────────────────
CREATE VIEW IF NOT EXISTS vw_visit_summary AS
SELECT
    v.visit_id,
    v.hospital,
    v.shift,
    v.arrival_day,
    v.arrival_hour,
    v.chief_complaint,
    v.esi_level,
    CASE v.esi_level
        WHEN 1 THEN 'Resuscitation'
        WHEN 2 THEN 'Emergent'
        WHEN 3 THEN 'Urgent'
        WHEN 4 THEN 'Less Urgent'
        WHEN 5 THEN 'Non-Urgent'
    END                                     AS esi_label,
    v.door_to_doc_min,
    v.total_los_min,
    ROUND(v.total_los_min / 60.0, 2)        AS total_los_hr,
    v.disposition,
    v.admit_flag,
    v.lwbs_flag,
    v.return_visit_72h,
    p.age,
    p.age_group,
    p.gender,
    p.insurance,
    o.patient_satisfaction,
    o.readmit_30d,
    ss.physicians_on,
    ss.nurses_on,
    ss.total_beds,
    ROUND(1.0 * ss.nurses_on / ss.physicians_on, 2) AS nurse_to_doc_ratio
FROM visits v
JOIN patients      p  ON v.patient_id  = p.patient_id
JOIN outcomes      o  ON v.visit_id    = o.visit_id
LEFT JOIN staff_shifts ss
    ON v.hospital = ss.hospital
    AND v.arrival_day = ss.day
    AND v.shift = ss.shift;


-- ── View 2: Hourly volume + wait time trends ──────────────────────────────
CREATE VIEW IF NOT EXISTS vw_hourly_volume AS
SELECT
    arrival_hour,
    shift,
    COUNT(*)                                AS visit_count,
    ROUND(AVG(door_to_doc_min), 1)          AS avg_door_to_doc_min,
    ROUND(AVG(total_los_min), 0)            AS avg_los_min,
    SUM(lwbs_flag)                          AS lwbs_count,
    ROUND(100.0 * SUM(lwbs_flag) / COUNT(*), 2) AS lwbs_rate_pct,
    ROUND(
        100.0 * SUM(CASE WHEN door_to_doc_min > 60 THEN 1 ELSE 0 END)
        / NULLIF(COUNT(*) - SUM(lwbs_flag), 0),
    2)                                      AS pct_exceed_1hr_wait
FROM visits
GROUP BY arrival_hour, shift
ORDER BY arrival_hour;


-- ── View 3: Hospital KPI dashboard ───────────────────────────────────────
CREATE VIEW IF NOT EXISTS vw_hospital_kpis AS
SELECT
    v.hospital,
    COUNT(*)                                AS total_visits,
    ROUND(AVG(v.door_to_doc_min), 1)        AS avg_door_to_doc_min,
    ROUND(AVG(v.total_los_min) / 60.0, 2)  AS avg_los_hr,
    ROUND(100.0 * SUM(v.lwbs_flag)  / COUNT(*), 2) AS lwbs_rate_pct,
    ROUND(100.0 * SUM(v.admit_flag) / COUNT(*), 2) AS admit_rate_pct,
    ROUND(100.0 * SUM(v.return_visit_72h) / COUNT(*), 2) AS return_72h_rate_pct,
    ROUND(AVG(o.patient_satisfaction), 2)  AS avg_satisfaction,
    ROUND(AVG(ss.physicians_on), 1)        AS avg_physicians_per_shift,
    ROUND(AVG(ss.nurses_on), 1)            AS avg_nurses_per_shift
FROM visits v
JOIN outcomes      o  ON v.visit_id = o.visit_id
LEFT JOIN staff_shifts ss
    ON v.hospital = ss.hospital
    AND v.arrival_day = ss.day
    AND v.shift = ss.shift
GROUP BY v.hospital;
