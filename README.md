# 🚨 ER Wait Time Analysis — SQL + Python

> *End-to-end ER operations analysis using SQLite, advanced SQL (CTEs, window functions, composite scoring), Python, and a 7-sheet Excel workbook. Built on 8,000 synthetic patient visits calibrated to ACEP national benchmarks.*

![SQL](https://img.shields.io/badge/SQL-SQLite-blue?logo=sqlite)
![Python](https://img.shields.io/badge/Python-3.10%2B-yellow?logo=python)
![Excel](https://img.shields.io/badge/Excel-openpyxl-green?logo=microsoft-excel)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

---

## Overview

Emergency Department wait times are a primary driver of patient satisfaction scores, LWBS (Left Without Being Seen) rates, and CMS quality penalties. This project builds a full analytics pipeline on ER operations data — from a normalized relational database to executive-ready SQL views, Python visualizations, and a structured Excel workbook.

**The emphasis is on SQL.** Python handles data generation and chart rendering. All business logic — aggregations, rankings, rolling averages, risk scoring, equity analysis — lives in SQL where it belongs.

---

## Key Results

| KPI | Value | Benchmark |
|---|---|---|
| Overall avg door-to-doc time | **79.7 min** | Target: < 60 min |
| LWBS rate | **2.23%** | Target: < 2% |
| Avg length of stay | **3.92 hours** | ACEP median: ~2.5h |
| ESI-1/2 on-time compliance | **see chart** | Target: > 80% |
| Night shift wait premium | **~55%** longer vs day | — |

---

## Project Structure

```
er-wait-time-analysis/
│
├── sql/
│   ├── schema/
│   │   └── 01_create_tables.sql       # Normalized schema, FK constraints, indexes
│   ├── views/
│   │   └── 02_create_views.sql        # 3 reusable analytical views
│   └── analysis/
│       └── 03_core_analysis.sql       # 10 production-grade analytical queries
│
├── src/
│   ├── data_generator.py              # ACEP-calibrated ER data simulation
│   └── analysis_runner.py             # SQL executor, chart builder, Excel exporter
│
├── data/
│   └── er_visits.db                   # SQLite database (4 tables, 3 views)
│
├── outputs/
│   ├── charts/                        # 6 publication-quality PNG charts
│   └/  excel/
│       └── er_wait_time_analysis.xlsx # 7-sheet workbook (auto-formatted)
│
├── run_analysis.py                    # Single-command pipeline entry point
├── requirements.txt
└── README.md
```

---

## Database Schema

```
patients (5,760 rows)           visits (8,000 rows)
──────────────────────          ──────────────────────────────
patient_id  PK                  visit_id       PK
age                             patient_id     FK → patients
gender                          hospital
insurance                       arrival_day / hour / minute
zip_code                        shift
age_group  (computed)           chief_complaint
                                esi_level
                                door_to_doc_min
staff_shifts (4,380 rows)       total_los_min
──────────────────────────      disposition
shift_id   PK                   admit_flag
hospital                        lwbs_flag
day / shift                     return_visit_72h
physicians_on
nurses_on                       outcomes (8,000 rows)
total_beds                      ──────────────────────────────
                                visit_id       PK → visits
                                patient_satisfaction
                                readmit_30d
```

**Views:**
- `vw_visit_summary` — full join across all 4 tables + derived columns
- `vw_hourly_volume` — hourly visit counts, wait times, LWBS rates
- `vw_hospital_kpis` — per-hospital performance dashboard

---

## SQL Highlights

### Window Functions
```sql
-- 7-day rolling average wait time
AVG(avg_wait_min) OVER (
    ORDER BY arrival_day
    ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
)

-- Hospital ranking + gap to best performer
RANK() OVER (ORDER BY avg_wait_min ASC),
avg_wait_min - MIN(avg_wait_min) OVER () AS gap_to_best
```

### Composite Risk Scoring (Pure SQL)
```sql
(CASE WHEN esi_level <= 2         THEN 25 ELSE 0 END)
+ (CASE WHEN return_visit_72h = 1 THEN 20 ELSE 0 END)
+ (CASE WHEN age >= 75            THEN 15 ELSE 0 END)
+ (CASE WHEN insurance='Self-Pay' THEN 10 ELSE 0 END)
+ (CASE WHEN door_to_doc > 60     THEN 10 ELSE 0 END)
AS risk_score
```

### Equity Analysis — Relative Wait vs Baseline
```sql
AVG(door_to_doc_min) /
AVG(AVG(door_to_doc_min)) FILTER (WHERE insurance = 'Private') OVER ()
AS wait_ratio_vs_private
```

### CTEs — Multi-Step Pipelines
```sql
WITH visit_counts AS (...),
segmented AS (
    SELECT *, NTILE(4) OVER (ORDER BY total_visits DESC) AS utilization_quartile
    FROM visit_counts
)
SELECT visit_segment, COUNT(*), SUM(ama_count)...
```

---

## Excel Workbook — 7 Sheets

| Sheet | Content |
|---|---|
| Overall KPIs | Single-row executive dashboard |
| ESI Compliance | ACEP benchmark vs actual, per ESI level |
| Hospital KPIs | All hospitals × 9 metrics |
| Hourly Volume | 24-hour breakdown with wait + LWBS |
| Insurance Equity | Wait times, LWBS, satisfaction by payer |
| Chief Complaints | Throughput by complaint, complexity rank |
| Scored Patients (Raw) | 2,000-row patient-level export |

---

## Charts

### Fig 1 — ESI Compliance vs ACEP Benchmarks
![ESI](outputs/charts/01_esi_compliance.png)

### Fig 2 — Hourly Volume & Wait Time (Night Surge)
![Hourly](outputs/charts/02_hourly_volume_wait.png)

### Fig 3 — Hospital Performance Comparison
![Hospitals](outputs/charts/03_hospital_comparison.png)

### Fig 4 — Insurance Equity Analysis
![Insurance](outputs/charts/04_insurance_equity.png)

### Fig 5 — Staffing Level vs Wait Time
![Staffing](outputs/charts/05_staffing_vs_wait.png)

### Fig 6 — 365-Day Wait Time Trend (7-Day Rolling Avg)
![Trend](outputs/charts/06_wait_time_trend.png)

---

## Quickstart

```bash
git clone https://github.com/Divyadhole/er-wait-time-analysis.git
cd er-wait-time-analysis

pip install -r requirements.txt
python run_analysis.py
```

To run SQL queries interactively:
```bash
sqlite3 data/er_visits.db
sqlite> .read sql/analysis/03_core_analysis.sql
```

---

## Skills Demonstrated

| Category | Detail |
|---|---|
| **SQL** | CTEs, window functions (RANK, NTILE, ROW_NUMBER, rolling AVG), conditional aggregation, subqueries, composite scoring, equity analysis, views, indexes |
| **Database Design** | Normalized schema (3NF), FK constraints, CHECK constraints, computed columns, index strategy |
| **Python** | Modular src/ structure, pandas, matplotlib, seaborn, sqlite3 |
| **Excel** | Multi-sheet workbook export with auto-formatted column widths |
| **Healthcare Domain** | ACEP ESI benchmarks, LWBS, door-to-doc time, patient satisfaction, equity analysis |
| **Analytics** | LWBS detection, overcrowding flags, super-utilizer segmentation, risk scoring |

---

*Part of a Healthcare Data Analyst Portfolio — Project 2 of 5.*
