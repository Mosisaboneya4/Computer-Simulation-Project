# Phase 7 quick auto-notes

- Baseline gap0: truck utilization 0.155, mean service 572.9 min.
- Baseline gap1.9: truck utilization 0.155, mean service 1036.9 min.

## S2 knee (2% marginal-improvement rule)
- gap0: knee not established (quick/preview run).
- gap1.9: knee not established (quick/preview run).

## S4 speed effect relative to S1 baseline
- S4_speed_1.10_baseline25|gap0: 571.6 min (-0.23% vs baseline).
- S4_speed_1.10_knee25|gap0: 571.6 min (-0.23% vs baseline).
- S4_speed_1.20_baseline25|gap0: 570.4 min (-0.43% vs baseline).
- S4_speed_1.20_knee25|gap0: 570.4 min (-0.43% vs baseline).
- S4_speed_1.30_baseline25|gap0: 570.1 min (-0.49% vs baseline).
- S4_speed_1.30_knee25|gap0: 570.1 min (-0.49% vs baseline).
- S4_speed_1.10_baseline25|gap1.9: 1037.9 min (+0.09% vs baseline).
- S4_speed_1.10_knee25|gap1.9: 1037.9 min (+0.09% vs baseline).
- S4_speed_1.20_baseline25|gap1.9: 1037.3 min (+0.03% vs baseline).
- S4_speed_1.20_knee25|gap1.9: 1037.3 min (+0.03% vs baseline).
- S4_speed_1.30_baseline25|gap1.9: 1038.1 min (+0.11% vs baseline).
- S4_speed_1.30_knee25|gap1.9: 1038.1 min (+0.11% vs baseline).

## Limitations / flags
- Truck-fleet, speed and distance results depend on ASSUMED distances (500/350/400 m) and BORROWED Taranto speeds.
- Static crane assignment reserves a dedicated pair of QCs per ship; other dedicated counts are a sensitivity, not a published ACT rule.
- Warm-up is a fixed 1-week deletion plus exact window-based KPI reconstruction, not a data-driven Welch truncation of the output series.
- Costs are normalised units; only the truck:QC ratio is interpretable.
