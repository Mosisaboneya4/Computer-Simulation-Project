# Phase 7 full auto-notes

- Baseline gap1.9: truck utilization 0.151, mean service 1038.3 min.

## S2 knee (within 2% of best observed mean service)
- gap0: knee not established (not in submitted core design).
- gap1.9: knee = 16 trucks.

## S4 speed effect relative to S1 baseline
- S4_speed_1.30_baseline25|gap1.9: 1040.0 min (+0.17% vs baseline).

## Limitations / flags
- Truck-fleet, speed and distance results depend on ASSUMED distances (500/350/400 m) and BORROWED Taranto speeds.
- Static crane assignment reserves a dedicated pair of QCs per ship; other dedicated counts are a sensitivity, not a published ACT rule.
- Warm-up is a fixed 1-week deletion plus exact window-based KPI reconstruction, not a data-driven Welch truncation of the output series.
- Costs are normalised units; only the truck:QC ratio is interpretable.
