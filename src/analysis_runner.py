"""
src/analysis_runner.py
Executes SQL queries via Python, generates charts, exports Excel.
SQL is the star — Python is the execution engine.
"""

import sqlite3
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import seaborn as sns
import numpy as np
from pathlib import Path

PALETTE = {
    "blue":    "#185FA5",
    "teal":    "#1D9E75",
    "amber":   "#BA7517",
    "red":     "#A32D2D",
    "purple":  "#534AB7",
    "coral":   "#D85A30",
    "neutral": "#5F5E5A",
    "light":   "#F1EFE8",
    "mid":     "#B4B2A9",
}

BASE = {
    "figure.facecolor": "white",
    "axes.facecolor":   "white",
    "axes.spines.top":  False,
    "axes.spines.right":False,
    "axes.spines.left": False,
    "axes.grid":        True,
    "axes.grid.axis":   "y",
    "grid.color":       "#ECEAE4",
    "grid.linewidth":   0.7,
    "font.family":      "DejaVu Sans",
    "axes.titlesize":   13,
    "axes.titleweight": "bold",
    "axes.labelsize":   11,
    "xtick.labelsize":  9.5,
    "ytick.labelsize":  9.5,
    "xtick.bottom":     False,
    "ytick.left":       False,
}


def q(conn, sql: str) -> pd.DataFrame:
    """Run a SQL query and return a DataFrame."""
    return pd.read_sql_query(sql, conn)


def run_all(db_path: str, charts_dir: str, excel_dir: str):
    Path(charts_dir).mkdir(parents=True, exist_ok=True)
    Path(excel_dir).mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)

    # ── Chart 1: ESI compliance vs ACEP benchmarks ──────────────────────
    esi_df = q(conn, """
        SELECT
            esi_level,
            CASE esi_level
                WHEN 1 THEN 'ESI-1\\nResuscitation'
                WHEN 2 THEN 'ESI-2\\nEmergent'
                WHEN 3 THEN 'ESI-3\\nUrgent'
                WHEN 4 THEN 'ESI-4\\nLess Urgent'
                WHEN 5 THEN 'ESI-5\\nNon-Urgent'
            END AS esi_label,
            COUNT(*) AS visits,
            ROUND(AVG(door_to_doc_min), 1) AS avg_wait,
            CASE esi_level
                WHEN 1 THEN 1 WHEN 2 THEN 15
                WHEN 3 THEN 30 WHEN 4 THEN 60 ELSE 120
            END AS target,
            ROUND(100.0 * SUM(
                CASE WHEN door_to_doc_min <= (
                    CASE esi_level WHEN 1 THEN 1 WHEN 2 THEN 15
                                   WHEN 3 THEN 30 WHEN 4 THEN 60 ELSE 120 END
                ) THEN 1 ELSE 0 END
            ) / COUNT(door_to_doc_min), 1) AS compliance_pct
        FROM visits GROUP BY esi_level ORDER BY esi_level
    """)

    with plt.rc_context(BASE):
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))

        colors = [PALETTE["red"] if c < 80 else PALETTE["teal"]
                  for c in esi_df["compliance_pct"]]
        bars = ax1.bar(esi_df["esi_label"], esi_df["compliance_pct"],
                       color=colors, width=0.6)
        ax1.axhline(80, color=PALETTE["neutral"], linestyle="--", lw=1.2,
                    label="80% benchmark threshold")
        for b, v in zip(bars, esi_df["compliance_pct"]):
            ax1.text(b.get_x() + b.get_width()/2, v + 1,
                     f"{v:.0f}%", ha="center", fontsize=9.5)
        ax1.set_ylim(0, 110)
        ax1.set_ylabel("Compliance Rate (%)")
        ax1.set_title("ACEP Benchmark Compliance by ESI Level")
        ax1.legend(fontsize=9)

        ax2.bar(esi_df["esi_label"], esi_df["avg_wait"],
                color=PALETTE["blue"], alpha=0.8, width=0.6, label="Actual avg wait")
        ax2.plot(esi_df["esi_label"], esi_df["target"],
                 "o--", color=PALETTE["red"], lw=1.5, markersize=6, label="ACEP target")
        ax2.set_ylabel("Door-to-Doc Time (minutes)")
        ax2.set_title("Actual vs Target Wait Time by ESI Level")
        ax2.legend(fontsize=9)

        fig.suptitle("Emergency Severity Index — ACEP Benchmark Analysis",
                     fontsize=14, fontweight="bold")
        fig.tight_layout()
        fig.savefig(f"{charts_dir}/01_esi_compliance.png", dpi=160, bbox_inches="tight")
        plt.close()
    print("  ✓ Chart 1: ESI compliance")

    # ── Chart 2: Hourly volume heatmap (day × hour) ──────────────────────
    hourly = q(conn, """
        SELECT arrival_hour, shift,
               COUNT(*) AS visits,
               ROUND(AVG(door_to_doc_min), 1) AS avg_wait
        FROM visits GROUP BY arrival_hour, shift ORDER BY arrival_hour
    """)

    with plt.rc_context({**BASE, "axes.grid": False}):
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(13, 7), sharex=True)

        ax1.bar(hourly["arrival_hour"], hourly["visits"],
                color=[PALETTE["teal"] if s == "Day"
                       else PALETTE["amber"] if s == "Evening"
                       else PALETTE["blue"]
                       for s in hourly["shift"]],
                width=0.85, edgecolor="white", linewidth=0.5)
        ax1.set_ylabel("Visit Volume")
        ax1.set_title("Hourly ER Volume — 365 Day Period")

        handles = [
            plt.Rectangle((0,0),1,1, fc=PALETTE["teal"],  label="Day shift (07:00-15:00)"),
            plt.Rectangle((0,0),1,1, fc=PALETTE["amber"], label="Evening shift (15:00-23:00)"),
            plt.Rectangle((0,0),1,1, fc=PALETTE["blue"],  label="Night shift (23:00-07:00)"),
        ]
        ax1.legend(handles=handles, fontsize=9, loc="upper left")

        ax2.plot(hourly["arrival_hour"], hourly["avg_wait"],
                 "o-", color=PALETTE["red"], lw=2, markersize=5)
        ax2.fill_between(hourly["arrival_hour"], hourly["avg_wait"],
                         alpha=0.12, color=PALETTE["red"])
        ax2.axhline(60, color=PALETTE["neutral"], linestyle="--", lw=1,
                    label="60-min threshold")
        ax2.set_ylabel("Avg Door-to-Doc (min)")
        ax2.set_xlabel("Hour of Day (0–23)")
        ax2.set_title("Average Wait Time by Hour — Night Surge Evident")
        ax2.set_xticks(range(24))
        ax2.legend(fontsize=9)

        fig.tight_layout()
        fig.savefig(f"{charts_dir}/02_hourly_volume_wait.png", dpi=160, bbox_inches="tight")
        plt.close()
    print("  ✓ Chart 2: Hourly volume + wait")

    # ── Chart 3: Hospital performance radar (4 metrics) ──────────────────
    hosp_df = q(conn, """
        SELECT v.hospital,
               ROUND(AVG(v.door_to_doc_min), 1)            AS avg_wait_min,
               ROUND(100.0 * SUM(v.lwbs_flag) / COUNT(*), 2) AS lwbs_pct,
               ROUND(AVG(o.patient_satisfaction), 2)        AS avg_satisfaction,
               ROUND(100.0 * SUM(v.return_visit_72h) / COUNT(*), 2) AS return_pct
        FROM visits v JOIN outcomes o ON v.visit_id = o.visit_id
        GROUP BY v.hospital ORDER BY avg_wait_min
    """)

    with plt.rc_context(BASE):
        fig, axes = plt.subplots(1, 4, figsize=(14, 5))
        metrics = [
            ("avg_wait_min",   "Avg Wait (min)",      False, PALETTE["blue"]),
            ("lwbs_pct",       "LWBS Rate (%)",        False, PALETTE["red"]),
            ("avg_satisfaction","Patient Satisfaction", True,  PALETTE["teal"]),
            ("return_pct",     "72h Return Rate (%)",  False, PALETTE["amber"]),
        ]
        for ax, (col, label, higher_better, color) in zip(axes, metrics):
            vals = hosp_df[col]
            bars = ax.barh(hosp_df["hospital"], vals, color=color, alpha=0.85, height=0.55)
            for bar, v in zip(bars, vals):
                ax.text(v + vals.max()*0.02,
                        bar.get_y() + bar.get_height()/2,
                        f"{v}", va="center", fontsize=8.5)
            ax.set_xlabel(label)
            ax.set_title(f"{'↑ Better' if higher_better else '↓ Better'}", fontsize=9,
                         color=PALETTE["neutral"])
            best = hosp_df.loc[vals.idxmax() if higher_better else vals.idxmin(), "hospital"]
            ax.axvline(vals.max() if higher_better else vals.min(),
                       color="green", linestyle=":", lw=1, alpha=0.6)
        fig.suptitle("Hospital Performance Comparison — 4 Key Metrics",
                     fontsize=13, fontweight="bold")
        fig.tight_layout()
        fig.savefig(f"{charts_dir}/03_hospital_comparison.png", dpi=160, bbox_inches="tight")
        plt.close()
    print("  ✓ Chart 3: Hospital comparison")

    # ── Chart 4: Insurance equity ─────────────────────────────────────────
    ins_df = q(conn, """
        SELECT p.insurance,
               COUNT(*) AS visits,
               ROUND(AVG(v.door_to_doc_min), 1) AS avg_wait_min,
               ROUND(100.0 * SUM(v.lwbs_flag) / COUNT(*), 2) AS lwbs_pct,
               ROUND(AVG(o.patient_satisfaction), 2) AS satisfaction
        FROM visits v JOIN patients p ON v.patient_id = p.patient_id
        JOIN outcomes o ON v.visit_id = o.visit_id
        GROUP BY p.insurance ORDER BY avg_wait_min DESC
    """)

    with plt.rc_context(BASE):
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.5))
        private_wait = ins_df.loc[ins_df["insurance"] == "Private", "avg_wait_min"].values[0]

        colors = [PALETTE["red"] if w > private_wait else PALETTE["teal"]
                  for w in ins_df["avg_wait_min"]]
        bars = ax1.barh(ins_df["insurance"], ins_df["avg_wait_min"],
                        color=colors, height=0.55)
        ax1.axvline(private_wait, color=PALETTE["neutral"], linestyle="--",
                    lw=1.2, label=f"Private baseline: {private_wait} min")
        for b, v in zip(bars, ins_df["avg_wait_min"]):
            ax1.text(v + 0.5, b.get_y() + b.get_height()/2,
                     f"{v} min", va="center", fontsize=9)
        ax1.set_xlabel("Avg Door-to-Doc (min)")
        ax1.set_title("Wait Time by Insurance\n(Red = above Private baseline)")
        ax1.legend(fontsize=9)

        bars2 = ax2.barh(ins_df["insurance"], ins_df["lwbs_pct"],
                         color=PALETTE["coral"], height=0.55, alpha=0.85)
        for b, v in zip(bars2, ins_df["lwbs_pct"]):
            ax2.text(v + 0.05, b.get_y() + b.get_height()/2,
                     f"{v}%", va="center", fontsize=9)
        ax2.set_xlabel("LWBS Rate (%)")
        ax2.set_title("Left Without Being Seen\nby Insurance Type")

        fig.suptitle("Healthcare Equity Analysis — ER Access by Insurance",
                     fontsize=13, fontweight="bold")
        fig.tight_layout()
        fig.savefig(f"{charts_dir}/04_insurance_equity.png", dpi=160, bbox_inches="tight")
        plt.close()
    print("  ✓ Chart 4: Insurance equity")

    # ── Chart 5: Staffing vs wait time scatter ────────────────────────────
    staff_df = q(conn, """
        SELECT v.hospital, v.shift,
               ROUND(AVG(ss.physicians_on), 1) AS avg_docs,
               COUNT(*) AS visits,
               ROUND(AVG(v.door_to_doc_min), 1) AS avg_wait,
               ROUND(100.0 * SUM(v.lwbs_flag) / COUNT(*), 2) AS lwbs_pct
        FROM visits v
        LEFT JOIN staff_shifts ss
            ON v.hospital=ss.hospital AND v.arrival_day=ss.day AND v.shift=ss.shift
        GROUP BY v.hospital, v.shift
    """)

    with plt.rc_context({**BASE, "axes.grid": False}):
        fig, ax = plt.subplots(figsize=(10, 5.5))
        shift_colors = {"Day": PALETTE["teal"], "Evening": PALETTE["amber"],
                        "Night": PALETTE["blue"]}
        for shift, grp in staff_df.groupby("shift"):
            ax.scatter(grp["avg_docs"], grp["avg_wait"],
                       s=grp["visits"] * 0.6,
                       c=shift_colors[shift], alpha=0.75,
                       edgecolors="white", linewidths=0.8,
                       label=f"{shift} shift", zorder=3)
            for _, row in grp.iterrows():
                ax.annotate(row["hospital"][:8],
                            (row["avg_docs"], row["avg_wait"]),
                            fontsize=7.5, color=PALETTE["neutral"],
                            xytext=(5, 3), textcoords="offset points")

        # Trend line
        x = staff_df["avg_docs"].values
        y = staff_df["avg_wait"].values
        z = np.polyfit(x, y, 1)
        p = np.poly1d(z)
        xline = np.linspace(x.min(), x.max(), 50)
        ax.plot(xline, p(xline), "--", color=PALETTE["neutral"], lw=1.2, alpha=0.7,
                label=f"Trend (slope={z[0]:.1f} min/doc)")

        ax.set_xlabel("Avg Physicians on Shift")
        ax.set_ylabel("Avg Door-to-Doc Wait (min)")
        ax.set_title("Staffing Level vs Wait Time\nBubble size = visit volume")
        ax.legend(fontsize=9)
        ax.spines["left"].set_visible(True)
        ax.spines["bottom"].set_visible(True)
        fig.tight_layout()
        fig.savefig(f"{charts_dir}/05_staffing_vs_wait.png", dpi=160, bbox_inches="tight")
        plt.close()
    print("  ✓ Chart 5: Staffing vs wait")

    # ── Chart 6: 7-day rolling average trend ─────────────────────────────
    trend = q(conn, """
        WITH daily AS (
            SELECT arrival_day,
                   ROUND(AVG(door_to_doc_min),1) AS avg_wait,
                   COUNT(*) AS visits
            FROM visits GROUP BY arrival_day
        )
        SELECT arrival_day, avg_wait, visits,
               ROUND(AVG(avg_wait) OVER (
                   ORDER BY arrival_day
                   ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
               ), 1) AS rolling_7d
        FROM daily ORDER BY arrival_day
    """)

    with plt.rc_context({**BASE, "axes.grid": False}):
        fig, ax = plt.subplots(figsize=(13, 4.5))
        ax.plot(trend["arrival_day"], trend["avg_wait"],
                color=PALETTE["mid"], lw=0.8, alpha=0.5, label="Daily avg")
        ax.plot(trend["arrival_day"], trend["rolling_7d"],
                color=PALETTE["blue"], lw=2, label="7-day rolling avg")
        ax.fill_between(trend["arrival_day"], trend["rolling_7d"],
                        alpha=0.1, color=PALETTE["blue"])
        ax.axhline(trend["avg_wait"].mean(), color=PALETTE["red"],
                   linestyle="--", lw=1.2, alpha=0.8,
                   label=f"Annual mean: {trend['avg_wait'].mean():.1f} min")
        ax.set_xlabel("Day of Year")
        ax.set_ylabel("Avg Door-to-Doc Wait (min)")
        ax.set_title("Wait Time Trend — 365 Days with 7-Day Rolling Average")
        ax.legend(fontsize=9)
        ax.spines["left"].set_visible(True)
        ax.spines["bottom"].set_visible(True)
        fig.tight_layout()
        fig.savefig(f"{charts_dir}/06_wait_time_trend.png", dpi=160, bbox_inches="tight")
        plt.close()
    print("  ✓ Chart 6: Rolling trend")

    # ── Excel Export ──────────────────────────────────────────────────────
    print("\n  Exporting Excel workbook...")
    excel_path = f"{excel_dir}/er_wait_time_analysis.xlsx"

    sheets = {
        "Overall KPIs": q(conn, """
            SELECT COUNT(*) total_visits,
                   ROUND(AVG(door_to_doc_min),1) avg_door_to_doc_min,
                   ROUND(AVG(total_los_min)/60.0,2) avg_los_hr,
                   ROUND(100.0*SUM(lwbs_flag)/COUNT(*),2) lwbs_rate_pct,
                   ROUND(100.0*SUM(admit_flag)/COUNT(*),2) admit_rate_pct,
                   ROUND(100.0*SUM(return_visit_72h)/COUNT(*),2) return_72h_pct
            FROM visits
        """),
        "ESI Compliance": q(conn, """
            SELECT esi_level, COUNT(*) visits,
                   ROUND(AVG(door_to_doc_min),1) avg_wait_min,
                   CASE esi_level WHEN 1 THEN 1 WHEN 2 THEN 15
                       WHEN 3 THEN 30 WHEN 4 THEN 60 ELSE 120 END target_min,
                   ROUND(100.0*SUM(CASE WHEN door_to_doc_min <=
                       (CASE esi_level WHEN 1 THEN 1 WHEN 2 THEN 15
                           WHEN 3 THEN 30 WHEN 4 THEN 60 ELSE 120 END)
                   THEN 1 ELSE 0 END)/COUNT(door_to_doc_min),1) compliance_pct
            FROM visits GROUP BY esi_level ORDER BY esi_level
        """),
        "Hospital KPIs": q(conn, "SELECT * FROM vw_hospital_kpis"),
        "Hourly Volume": q(conn, "SELECT * FROM vw_hourly_volume ORDER BY arrival_hour"),
        "Insurance Equity": q(conn, """
            SELECT p.insurance, COUNT(*) visits,
                   ROUND(AVG(v.door_to_doc_min),1) avg_wait_min,
                   ROUND(100.0*SUM(v.lwbs_flag)/COUNT(*),2) lwbs_pct,
                   ROUND(AVG(o.patient_satisfaction),2) avg_satisfaction,
                   ROUND(100.0*SUM(o.readmit_30d)/COUNT(*),2) readmit_30d_pct
            FROM visits v JOIN patients p ON v.patient_id=p.patient_id
            JOIN outcomes o ON v.visit_id=o.visit_id
            GROUP BY p.insurance ORDER BY avg_wait_min DESC
        """),
        "Chief Complaints": q(conn, """
            SELECT chief_complaint, COUNT(*) visits,
                   ROUND(AVG(esi_level),2) avg_esi,
                   ROUND(AVG(door_to_doc_min),1) avg_wait_min,
                   ROUND(AVG(total_los_min)/60.0,2) avg_los_hr,
                   ROUND(100.0*SUM(admit_flag)/COUNT(*),1) admit_pct
            FROM visits GROUP BY chief_complaint ORDER BY avg_los_hr DESC
        """),
        "Scored Patients (Raw)": q(conn, """
            SELECT v.visit_id, v.hospital, v.chief_complaint, v.esi_level,
                   v.door_to_doc_min, p.age, p.insurance, v.disposition,
                   o.patient_satisfaction, o.readmit_30d
            FROM visits v JOIN patients p ON v.patient_id=p.patient_id
            JOIN outcomes o ON v.visit_id=o.visit_id
            LIMIT 2000
        """),
    }

    with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
        for sheet_name, df in sheets.items():
            df.to_excel(writer, sheet_name=sheet_name, index=False)
            ws = writer.sheets[sheet_name]
            # Auto-width columns
            for col in ws.columns:
                max_len = max(len(str(cell.value or "")) for cell in col) + 3
                ws.column_dimensions[col[0].column_letter].width = min(max_len, 35)

    print(f"  ✓ Excel workbook → {excel_path} ({len(sheets)} sheets)")
    conn.close()
