# Alexandria data verification (Phase 1)

Source: `data/raw/alexandria_ships_2014.csv` and `data/raw/container_terminal_data_pack.md` (Section 3).

## Per-ship TEU identity check (DERIVED check)

Rule: `discharge_20ft + 2 * discharge_40ft == discharge_TEU`, same for load, and `discharge_TEU + load_TEU == total_TEU`.

Result: **PASS for all 12 ships** (checked by script, 2026-12-08).

## Totals check

| Quantity | Computed | Data pack / paper | Match |
|---|---:|---:|---|
| Total TEU (12 ships) | 9,531 | 9,531 | YES |
| Total actual operation minutes (reported) | 11,353 | 11,353 | YES |
| Total paper model minutes | 6,403 | 6,403 | YES |
| Actual reduction (paper model vs actual) | (11353-6403)/11353 = 43.6% | Paper text claims 54% (known mismatch) | MISMATCH noted; do not quote 54% |

## Timestamp consistency

`op_end - op_start == actual_op_minutes_reported` for all 12 ships: **PASS**.

Note: Ship 1 end time is printed as "08:00 M" in the paper; data pack/CSV uses 2014-03-03 20:00 (960 min after 04:00). This is an **inference** flagged in the data pack. Kept as-is.

## Interarrival times (start-to-start, minutes)

Computed from timestamps (ships in CSV order): 1260, 1230, 1005, 1215, 225, 1455, 315, 1125, 630, 555, 300 (n=11). Matches CSV column `interarrival_from_prev_start_min`.

Summary (DERIVED, n=11): mean = 846.8 min (~14.1 h), std = 450.1 min, CV = 0.53, min = 225, max = 1455.

## Berth occupancy (DERIVED proxy, not a direct observation)

- Total ship-operation minutes = 11,353 (sum of per-ship operation durations; includes overlapping ships).
- Observation span (first start to last end) = 11,940 min = 8.2917 days.
- Occupancy over span, 3 berths: 11,353 / (3 * 11,940) = 0.3169 (31.7%).
- Occupancy over 7-day window, 3 berths: 11,353 / (3 * 7 * 24 * 60) = 0.3754 (37.5%).

**Caveat:** These are derived proxies. The "correct" denominator depends on the modeled calendar window (the real data covers ~8.29 days but the assignment frames a 1-week reference; 9,531 TEU/week matches 500,000/52). Also overlapping ships mean berth occupancy is not the same as "one ship at a time". This will be defined precisely in Phase 3/4.

## Weekly throughput consistency (DERIVED)

9,531 TEU in the observed week ≈ 500,000 / 52 = 9,615 TEU/week. Consistent (0.9% difference). The 500,000 TEU/year is reported as current annual throughput (REAL, ALX-2).
