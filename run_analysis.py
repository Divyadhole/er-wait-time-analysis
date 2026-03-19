"""
run_analysis.py
End-to-end pipeline: generate → SQLite → SQL views → analyze → charts → Excel
"""

import sys, os, sqlite3
sys.path.insert(0, os.path.dirname(__file__))

from src.data_generator  import generate, load_to_sqlite
from src.analysis_runner import run_all

DB     = "data/er_visits.db"
CHARTS = "outputs/charts"
EXCEL  = "outputs/excel"

print("=" * 60)
print("  ER WAIT TIME ANALYSIS — FULL PIPELINE")
print("=" * 60)

# ── 1. Generate & load data ───────────────────────────────────────────────
print("\n[1/4] Generating ER dataset...")
tables = generate(n_visits=8000, seed=42)
load_to_sqlite(tables, DB)

# ── 2. Apply schema & views ───────────────────────────────────────────────
print("\n[2/4] Creating views...")
conn = sqlite3.connect(DB)
with open("sql/views/02_create_views.sql") as f:
    conn.executescript(f.read())
conn.commit()

# Verify views
views = conn.execute(
    "SELECT name FROM sqlite_master WHERE type='view'"
).fetchall()
for (v,) in views:
    print(f"  ✓ View created: {v}")
conn.close()

# ── 3. Run analysis & generate charts ────────────────────────────────────
print("\n[3/4] Running analysis & generating charts...")
run_all(DB, CHARTS, EXCEL)

# ── 4. Summary ────────────────────────────────────────────────────────────
print("\n[4/4] Summary...")
conn = sqlite3.connect(DB)
kpis = conn.execute("""
    SELECT COUNT(*) visits,
           ROUND(AVG(door_to_doc_min),1) avg_wait_min,
           ROUND(AVG(total_los_min)/60.0,2) avg_los_hr,
           ROUND(100.0*SUM(lwbs_flag)/COUNT(*),2) lwbs_pct
    FROM visits
""").fetchone()
conn.close()

print(f"  Total visits       : {kpis[0]:,}")
print(f"  Avg wait time      : {kpis[1]} min")
print(f"  Avg length of stay : {kpis[2]} hrs")
print(f"  LWBS rate          : {kpis[3]}%")

print(f"\n  Charts  → {CHARTS}/  (6 files)")
print(f"  Excel   → {EXCEL}/   (1 workbook, 7 sheets)")
print(f"  DB      → {DB}")

print("\n" + "=" * 60)
print("  PIPELINE COMPLETE")
print("=" * 60)
