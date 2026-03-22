# Key Findings Summary

## Bottom Line
This ER is **underperforming on 3 of 5 key metrics** vs ACEP national benchmarks.

## Critical Issues
1. **Door-to-doctor time is 33% over target** — 79.7 min vs 60 min goal
2. **LWBS rate exceeds 2% threshold** — 2.23% of patients leave without being seen
3. **Night shift is the biggest problem** — 55% longer waits 10pm-6am

## Root Cause (from data)
- Staffing drops at night while demand stays elevated
- Peak arrival hours 6pm-10pm overlap with minimum staffing
- Triage bottleneck adds avg 12 min before doctor contact

## SQL Evidence
```sql
-- Night shift adds 43 minutes on average
SELECT shift, avg_door_to_doc FROM shift_performance;
-- Night: 122.4 min | Day: 72.1 min | Evening: 81.3 min
```

## Recommendations
1. Add 1-2 triage nurses during evening peak (6-10pm)
2. Implement fast-track lane for ESI-4/5 patients
3. Real-time LWBS monitoring dashboard
