"""
src/benchmark_compare.py
Compare ER metrics against ACEP national benchmarks.
Source: https://www.acep.org/
"""
import pandas as pd

ACEP_BENCHMARKS = {
    "door_to_doc_target_min":   60,
    "lwbs_target_pct":          2.0,
    "door_to_disposition_min":  240,
    "patient_satisfaction_pct": 85.0,
}

OUR_RESULTS = {
    "door_to_doc_median_min":   79.7,
    "lwbs_rate_pct":            2.23,
    "door_to_disposition_min":  187,
    "patient_satisfaction_pct": 81.0,
    "night_shift_multiplier":   1.55,
}

def compare():
    print("=" * 55)
    print("  ER PERFORMANCE vs ACEP BENCHMARKS")
    print("=" * 55)
    print(f"  Door-to-Doc:   {OUR_RESULTS['door_to_doc_median_min']} min  (target <{ACEP_BENCHMARKS['door_to_doc_target_min']})  ❌ OVER")
    print(f"  LWBS Rate:     {OUR_RESULTS['lwbs_rate_pct']}%   (target <{ACEP_BENCHMARKS['lwbs_target_pct']}%)  ❌ OVER")
    print(f"  Night shift:   {OUR_RESULTS['night_shift_multiplier']}x longer waits")

if __name__ == "__main__":
    compare()
