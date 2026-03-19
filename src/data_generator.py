"""
src/data_generator.py
Generates a realistic Emergency Room operations dataset.
Calibrated to ACEP (American College of Emergency Physicians) benchmarks:
  - National median door-to-physician time: ~24 minutes
  - National median LOS: ~2.5 hours
  - Left Without Being Seen (LWBS) rate: ~2%
"""

import numpy as np
import pandas as pd
import sqlite3
from pathlib import Path

# ── Benchmark constants ──────────────────────────────────────────────────────
ESI_LEVELS = {
    1: {"label": "Resuscitation",  "target_door_to_doc": 0,  "weight": 0.02},
    2: {"label": "Emergent",       "target_door_to_doc": 15, "weight": 0.11},
    3: {"label": "Urgent",         "target_door_to_doc": 30, "weight": 0.38},
    4: {"label": "Less Urgent",    "target_door_to_doc": 60, "weight": 0.32},
    5: {"label": "Non-Urgent",     "target_door_to_doc": 120,"weight": 0.17},
}

CHIEF_COMPLAINTS = {
    "Chest Pain":         {"esi_skew": [0,.30,.45,.20,.05], "admit_rate": 0.42},
    "Shortness of Breath":{"esi_skew": [0,.25,.45,.25,.05], "admit_rate": 0.38},
    "Abdominal Pain":     {"esi_skew": [0,.08,.40,.38,.14], "admit_rate": 0.25},
    "Altered Mental Status":{"esi_skew":[0,.20,.50,.25,.05],"admit_rate": 0.55},
    "Fever":              {"esi_skew": [0,.05,.30,.40,.25], "admit_rate": 0.18},
    "Fall/Injury":        {"esi_skew": [0,.05,.25,.45,.25], "admit_rate": 0.20},
    "Headache":           {"esi_skew": [0,.05,.30,.40,.25], "admit_rate": 0.12},
    "Back Pain":          {"esi_skew": [0,.02,.15,.45,.38], "admit_rate": 0.08},
    "Nausea/Vomiting":    {"esi_skew": [0,.02,.20,.42,.36], "admit_rate": 0.14},
    "Laceration/Wound":   {"esi_skew": [0,.01,.10,.50,.39], "admit_rate": 0.05},
    "Urinary Symptoms":   {"esi_skew": [0,.01,.12,.48,.39], "admit_rate": 0.10},
    "Stroke Symptoms":    {"esi_skew": [0,.30,.55,.15,.00], "admit_rate": 0.72},
}

SHIFTS = {
    "Day":   {"hours": range(7, 15),  "staff_modifier": 1.0},
    "Evening":{"hours": range(15, 23),"staff_modifier": 0.85},
    "Night": {"hours": range(23, 31), "staff_modifier": 0.65},
}

_raw = [
    0.018, 0.012, 0.009, 0.008, 0.009, 0.013,
    0.022, 0.032, 0.042, 0.050, 0.055, 0.058,
    0.060, 0.062, 0.063, 0.065, 0.063, 0.060,
    0.056, 0.052, 0.048, 0.042, 0.035, 0.026,
]
ARRIVAL_HOUR_WEIGHTS = [w / sum(_raw) for w in _raw]

INSURANCE_TYPES = ["Medicare","Medicaid","Private","Self-Pay","Other"]
INSURANCE_WEIGHTS = [0.38, 0.22, 0.30, 0.07, 0.03]

DISPOSITION_MAP = {
    "Admitted":       0.28,
    "Discharged":     0.62,
    "Transfer":       0.04,
    "AMA":            0.02,
    "LWBS":           0.02,
    "Obs/Hold":       0.02,
}

HOSPITALS = {
    "Metro General":    {"beds": 450, "trauma": True,  "volume_factor": 1.4},
    "St. Mary's":       {"beds": 280, "trauma": False, "volume_factor": 1.0},
    "Riverside Medical":{"beds": 200, "trauma": False, "volume_factor": 0.8},
    "County Hospital":  {"beds": 380, "trauma": True,  "volume_factor": 1.2},
}


def generate(n_visits: int = 8000, seed: int = 42) -> dict[str, pd.DataFrame]:
    """
    Returns a dict of DataFrames keyed by table name.
    Schema: visits, patients, staff_shifts, outcomes
    """
    rng = np.random.default_rng(seed)

    # ── Patients (some patients visit multiple times) ─────────────────────
    n_patients = int(n_visits * 0.72)
    patients = pd.DataFrame({
        "patient_id": range(1, n_patients + 1),
        "age":        np.clip(rng.normal(52, 20, n_patients).astype(int), 0, 99),
        "gender":     rng.choice(["M","F","Other"], n_patients, p=[0.47,0.51,0.02]),
        "insurance":  rng.choice(INSURANCE_TYPES, n_patients, p=INSURANCE_WEIGHTS),
        "zip_code":   rng.choice([f"{z:05d}" for z in rng.integers(10000,99999,50)], n_patients),
    })
    patients["age_group"] = pd.cut(
        patients["age"], bins=[0,17,44,64,74,99],
        labels=["Pediatric","Adult","Middle-Aged","Senior","Elderly"]
    )

    # ── Visits ────────────────────────────────────────────────────────────
    # Sample patient_ids (allow repeats → return visits)
    visit_patient_ids = rng.choice(patients["patient_id"], n_visits, replace=True)

    complaints = list(CHIEF_COMPLAINTS.keys())
    complaint_weights = np.array([1/len(complaints)]*len(complaints))
    visit_complaints = rng.choice(complaints, n_visits, p=complaint_weights)

    # ESI levels based on chief complaint skew
    esi_levels = np.array([
        rng.choice([1,2,3,4,5], p=CHIEF_COMPLAINTS[c]["esi_skew"])
        for c in visit_complaints
    ])

    # Arrival times — 365 days, hour weighted by real patterns
    days = rng.integers(1, 366, n_visits)
    hours = rng.choice(range(24), n_visits, p=ARRIVAL_HOUR_WEIGHTS)
    minutes = rng.integers(0, 60, n_visits)
    arrival_minutes = days * 1440 + hours * 60 + minutes

    # Shift determination
    def get_shift(h):
        if 7 <= h < 15:  return "Day"
        if 15 <= h < 23: return "Evening"
        return "Night"

    shifts = [get_shift(h) for h in hours]

    # Hospital assignment
    hosp_names = list(HOSPITALS.keys())
    hosp_weights = np.array([v["volume_factor"] for v in HOSPITALS.values()])
    hosp_weights /= hosp_weights.sum()
    visit_hospitals = rng.choice(hosp_names, n_visits, p=hosp_weights)

    # ── Wait times: log-normal, modulated by ESI + shift + congestion ────
    base_wait = np.array([ESI_LEVELS[e]["target_door_to_doc"] for e in esi_levels])
    shift_mod = np.array([
        1.0 if s == "Day" else (1.25 if s == "Evening" else 1.55)
        for s in shifts
    ])
    # Congestion noise
    congestion = rng.lognormal(0, 0.3, n_visits)

    door_to_doc = np.clip(
        base_wait * shift_mod * congestion + rng.integers(2, 15, n_visits),
        1, 480
    ).astype(int)

    # LWBS patients never see a doctor
    disposition = rng.choice(list(DISPOSITION_MAP), n_visits, p=list(DISPOSITION_MAP.values()))
    door_to_doc = np.where(disposition == "LWBS", np.nan, door_to_doc)

    # LOS: door-to-doc + treatment + dispo time (log-normal)
    treatment_time = rng.lognormal(3.8, 0.6, n_visits).astype(int)  # ~45-120 min
    dispo_time = rng.integers(15, 90, n_visits)
    total_los = np.where(
        disposition == "LWBS",
        rng.integers(20, 80, n_visits),
        door_to_doc + treatment_time + dispo_time
    ).astype(float)
    total_los = np.clip(total_los, 20, 720)

    # Admitted patients have longer LOS
    total_los = np.where(
        np.isin(disposition, ["Admitted","Obs/Hold"]),
        total_los * rng.uniform(1.5, 2.5, n_visits),
        total_los
    )

    # Left Against Medical Advice flag
    left_ama = (disposition == "AMA").astype(int)

    # Return visit within 72h flag (correlated with AMA + ESI 4-5)
    return_72h = (
        (rng.random(n_visits) < 0.08) &
        ((left_ama == 1) | (esi_levels >= 4))
    ).astype(int)

    visits = pd.DataFrame({
        "visit_id":         range(1, n_visits + 1),
        "patient_id":       visit_patient_ids,
        "hospital":         visit_hospitals,
        "arrival_day":      days,
        "arrival_hour":     hours,
        "arrival_minute":   minutes,
        "shift":            shifts,
        "chief_complaint":  visit_complaints,
        "esi_level":        esi_levels,
        "door_to_doc_min":  door_to_doc,
        "total_los_min":    total_los.astype(int),
        "disposition":      disposition,
        "left_ama":         left_ama,
        "return_visit_72h": return_72h,
        "admit_flag":       (np.isin(disposition, ["Admitted","Obs/Hold"])).astype(int),
        "lwbs_flag":        (disposition == "LWBS").astype(int),
    })

    # ── Staff Shifts ──────────────────────────────────────────────────────
    shift_records = []
    for hosp in hosp_names:
        for day in range(1, 366):
            for shift_name in ["Day","Evening","Night"]:
                beds = HOSPITALS[hosp]["beds"]
                base_docs = max(2, int(beds / 80))
                shift_rec = {
                    "shift_id":       f"{hosp[:3].upper()}-{day:03d}-{shift_name[:1]}",
                    "hospital":       hosp,
                    "day":            day,
                    "shift":          shift_name,
                    "physicians_on":  max(1, int(base_docs * SHIFTS[shift_name]["staff_modifier"])
                                        + rng.integers(-1, 2)),
                    "nurses_on":      max(2, int(base_docs * 2.5 * SHIFTS[shift_name]["staff_modifier"])
                                        + rng.integers(-1, 2)),
                    "total_beds":     beds,
                }
                shift_records.append(shift_rec)
    staff_shifts = pd.DataFrame(shift_records)

    # ── Outcomes ──────────────────────────────────────────────────────────
    outcomes = visits[["visit_id","patient_id","disposition","admit_flag",
                        "lwbs_flag","return_visit_72h","left_ama"]].copy()
    outcomes["patient_satisfaction"] = np.where(
        outcomes["lwbs_flag"] == 1,
        np.nan,
        np.clip(rng.normal(3.8, 0.9, n_visits), 1, 5).round(1)
    )
    outcomes["readmit_30d"] = (rng.random(n_visits) < np.where(
        outcomes["admit_flag"] == 1, 0.18, 0.05
    )).astype(int)

    return {
        "patients":    patients,
        "visits":      visits,
        "staff_shifts":staff_shifts,
        "outcomes":    outcomes,
    }


def load_to_sqlite(tables: dict[str, pd.DataFrame], db_path: str):
    """Load all tables into SQLite database."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    for name, df in tables.items():
        df.to_sql(name, conn, if_exists="replace", index=False)
        print(f"  ✓ Table '{name}': {len(df):,} rows, {df.shape[1]} columns")
    conn.close()
    print(f"  ✓ Database saved → {db_path}")
