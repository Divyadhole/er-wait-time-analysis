-- ============================================================
-- schema/01_create_tables.sql
-- ER Wait Time Analysis — Database Schema
-- ============================================================

-- Drop existing tables (safe re-run)
DROP TABLE IF EXISTS outcomes;
DROP TABLE IF EXISTS visits;
DROP TABLE IF EXISTS staff_shifts;
DROP TABLE IF EXISTS patients;
DROP VIEW IF EXISTS vw_visit_summary;
DROP VIEW IF EXISTS vw_hourly_volume;
DROP VIEW IF EXISTS vw_hospital_kpis;

-- ── Patients ──────────────────────────────────────────────────────────────
CREATE TABLE patients (
    patient_id      INTEGER PRIMARY KEY,
    age             INTEGER         NOT NULL CHECK (age BETWEEN 0 AND 120),
    gender          TEXT            NOT NULL CHECK (gender IN ('M','F','Other')),
    insurance       TEXT            NOT NULL,
    zip_code        TEXT,
    age_group       TEXT            GENERATED ALWAYS AS (
        CASE
            WHEN age < 18  THEN 'Pediatric'
            WHEN age < 45  THEN 'Adult'
            WHEN age < 65  THEN 'Middle-Aged'
            WHEN age < 75  THEN 'Senior'
            ELSE                'Elderly'
        END
    ) STORED
);

-- ── Visits ────────────────────────────────────────────────────────────────
CREATE TABLE visits (
    visit_id            INTEGER PRIMARY KEY,
    patient_id          INTEGER         NOT NULL REFERENCES patients(patient_id),
    hospital            TEXT            NOT NULL,
    arrival_day         INTEGER         NOT NULL CHECK (arrival_day BETWEEN 1 AND 365),
    arrival_hour        INTEGER         NOT NULL CHECK (arrival_hour BETWEEN 0 AND 23),
    arrival_minute      INTEGER         NOT NULL CHECK (arrival_minute BETWEEN 0 AND 59),
    shift               TEXT            NOT NULL CHECK (shift IN ('Day','Evening','Night')),
    chief_complaint     TEXT            NOT NULL,
    esi_level           INTEGER         NOT NULL CHECK (esi_level BETWEEN 1 AND 5),
    door_to_doc_min     REAL,                       -- NULL if LWBS
    total_los_min       INTEGER         NOT NULL,
    disposition         TEXT            NOT NULL,
    left_ama            INTEGER         NOT NULL DEFAULT 0 CHECK (left_ama IN (0,1)),
    return_visit_72h    INTEGER         NOT NULL DEFAULT 0 CHECK (return_visit_72h IN (0,1)),
    admit_flag          INTEGER         NOT NULL DEFAULT 0 CHECK (admit_flag IN (0,1)),
    lwbs_flag           INTEGER         NOT NULL DEFAULT 0 CHECK (lwbs_flag IN (0,1))
);

-- ── Staff Shifts ──────────────────────────────────────────────────────────
CREATE TABLE staff_shifts (
    shift_id        TEXT            PRIMARY KEY,
    hospital        TEXT            NOT NULL,
    day             INTEGER         NOT NULL CHECK (day BETWEEN 1 AND 365),
    shift           TEXT            NOT NULL CHECK (shift IN ('Day','Evening','Night')),
    physicians_on   INTEGER         NOT NULL CHECK (physicians_on > 0),
    nurses_on       INTEGER         NOT NULL CHECK (nurses_on > 0),
    total_beds      INTEGER         NOT NULL
);

-- ── Outcomes ──────────────────────────────────────────────────────────────
CREATE TABLE outcomes (
    visit_id                INTEGER PRIMARY KEY REFERENCES visits(visit_id),
    patient_id              INTEGER NOT NULL,
    disposition             TEXT    NOT NULL,
    admit_flag              INTEGER NOT NULL,
    lwbs_flag               INTEGER NOT NULL,
    return_visit_72h        INTEGER NOT NULL,
    left_ama                INTEGER NOT NULL,
    patient_satisfaction    REAL,               -- NULL if LWBS (never scored)
    readmit_30d             INTEGER NOT NULL DEFAULT 0
);

-- ── Indexes ───────────────────────────────────────────────────────────────
CREATE INDEX idx_visits_hospital   ON visits(hospital);
CREATE INDEX idx_visits_esi        ON visits(esi_level);
CREATE INDEX idx_visits_shift      ON visits(shift);
CREATE INDEX idx_visits_patient    ON visits(patient_id);
CREATE INDEX idx_visits_complaint  ON visits(chief_complaint);
CREATE INDEX idx_staff_hospital    ON staff_shifts(hospital, day, shift);
