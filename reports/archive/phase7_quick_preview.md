# Phase 7 experiments

Generated from `reports/tables/phase7_quick_per_replication.csv` by `scripts/write_phase7_report.py`. Do not edit by hand.

**Status: SMOKE PREVIEW ONLY - NOT VALIDATED FINDINGS.** 3 replications and a coarse truck sweep. Do not quote these numbers as results.

## Setup

- 5 simulated weeks, first week deleted as warm-up, 4 measured weeks.
- Stochastic Erlang(3) arrivals fitted in Phase 2; seeds master+replication.
- 3 replications per scenario.
- Two QC non-productive-gap settings are run for every scenario:
  - `gap0`: mechanism only (no hidden non-productive time).
  - `gap1.9`: Phase-6 calibrated gap (1.9 min per QC move).

## Baseline (S1, 25 trucks, pooled FCFS)

| Gap | Replications | Mean service (95% CI) | Throughput (TEU/wk) | QC util | Truck util |
|---|---:|---:|---:|---:|---:|
| gap0 | 3 | 542.9 [284.2, 801.5] | 9540 | 25.3% | 15.2% |
| gap1.9 | 3 | 982.7 [534.6, 1430.9] | 9393 | 46.8% | 15.1% |

QC starvation fraction and wait totals at baseline:

| Gap | QC starvation | Job wait for truck (min, total) | Truck wait for YC (min, total) |
|---|---:|---:|---:|
| gap0 | 7.8% | 1,287,724 | 128,055 |
| gap1.9 | 3.3% | 1,246,851 | 140,205 |

`job_waiting_for_truck_min_total` is container-job time spent waiting to acquire a truck from the pool. It is **not** truck time waiting for a quay crane; the legacy field `truck_waiting_for_qc_min_total` was renamed for this reason.

## S2 truck-fleet sweep and knee

| Gap | Knee (2% rule) | Service at 4 | 25 | 40 | Knee |
|---|---:|---:|---:|---:|---:|
| gap0 | n/a | 2074.1 | 542.9 | 536.1 | - |
| gap1.9 | n/a | 2155.6 | 982.7 | 976.1 | - |

The coarse preview sweep (4/25/40) cannot establish a knee under the 2% rule; run `--full` for the 4-40 sweep.

## S4 truck-speed sensitivity

| Scenario | Replications | Mean service (95% CI) | Throughput | QC util | Truck util |
|---|---:|---:|---:|---:|---:|
| S4_speed_1.10_baseline25 | 3 | 541.9 [284.5, 799.2] (-0.18% vs base) | 9540 | 25.3% | 14.6% |
| S4_speed_1.10_knee25 | 3 | 541.9 [284.5, 799.2] (-0.18% vs base) | 9540 | 25.3% | 14.6% |
| S4_speed_1.20_baseline25 | 3 | 541.1 [284.4, 797.8] (-0.32% vs base) | 9540 | 25.3% | 14.2% |
| S4_speed_1.20_knee25 | 3 | 541.1 [284.4, 797.8] (-0.32% vs base) | 9540 | 25.3% | 14.2% |
| S4_speed_1.30_baseline25 | 3 | 540.1 [284.3, 795.9] (-0.51% vs base) | 9540 | 25.3% | 13.8% |
| S4_speed_1.30_knee25 | 3 | 540.1 [284.3, 795.9] (-0.51% vs base) | 9540 | 25.3% | 13.8% |
| S4_speed_1.10_baseline25 | 3 | 983.7 [534.1, 1433.3] (+0.10% vs base) | 9393 | 46.8% | 14.6% |
| S4_speed_1.10_knee25 | 3 | 983.7 [534.1, 1433.3] (+0.10% vs base) | 9393 | 46.8% | 14.6% |
| S4_speed_1.20_baseline25 | 3 | 984.1 [534.0, 1434.3] (+0.14% vs base) | 9393 | 46.8% | 14.1% |
| S4_speed_1.20_knee25 | 3 | 984.1 [534.0, 1434.3] (+0.14% vs base) | 9393 | 46.8% | 14.1% |
| S4_speed_1.30_baseline25 | 3 | 985.0 [534.3, 1435.7] (+0.23% vs base) | 9393 | 46.8% | 13.8% |
| S4_speed_1.30_knee25 | 3 | 985.0 [534.3, 1435.7] (+0.23% vs base) | 9393 | 46.8% | 13.8% |

Speed multipliers apply to the ASSUMED truck distances (500/350/400 m) with BORROWED Taranto speeds. A flat response means truck travel is not the binding constraint at 25 trucks.

## S3 / S5 dispatching placeholders (not implemented)

`policy.dispatch` and `policy.qc_reassign_on_side_complete` are inert in the current model: it runs one pooled-FCFS truck pool and one crane-assignment rule. These scenarios are emitted with `implemented = 0` and are identical to S1 by construction. They are reported only to document the gap, and must not be interpreted as policy effects.

| Scenario | Gap | Identical to baseline? | Implemented |
|---|---|---|---:|
| S3_dedicated_static | gap0 | yes | 0 |
| S3_nearest_available | gap0 | yes | 0 |
| S5_pooled_fcfs | gap0 | yes | 0 |
| S5_integrated | gap0 | yes | 0 |
| S3_dedicated_static | gap1.9 | yes | 0 |
| S3_nearest_available | gap1.9 | yes | 0 |
| S5_pooled_fcfs | gap1.9 | yes | 0 |
| S5_integrated | gap1.9 | yes | 0 |

## Sensitivities

| Scenario | Gap | Replications | Mean service (95% CI) | Throughput | QC util | Truck util |
|---|---|---:|---:|---:|---:|---:|
| Sensitivity_distance_1x | gap0 | 3 | 542.9 [284.2, 801.5] | 9540 | 25.3% | 15.2% |
| Sensitivity_distance_1x | gap1.9 | 3 | 982.7 [534.6, 1430.9] | 9393 | 46.8% | 15.1% |
| Sensitivity_distance_2x | gap0 | 3 | 547.0 [287.5, 806.4] | 9540 | 25.3% | 20.9% |
| Sensitivity_distance_2x | gap1.9 | 3 | 981.2 [537.6, 1424.9] | 9393 | 46.8% | 20.8% |
| Sensitivity_distance_3x | gap0 | 3 | 557.7 [286.4, 828.9] | 9540 | 25.3% | 26.6% |
| Sensitivity_distance_3x | gap1.9 | 3 | 992.3 [541.2, 1443.4] | 9393 | 46.8% | 26.5% |
| Sensitivity_exponential_arrivals | gap0 | 3 | 535.1 [304.7, 765.5] | 8544 | 24.4% | 14.6% |
| Sensitivity_exponential_arrivals | gap1.9 | 3 | 963.3 [578.0, 1348.6] | 8290 | 44.8% | 14.5% |
| Sensitivity_max_qcs_2 | gap0 | 3 | 631.4 [348.3, 914.5] | 9540 | 25.3% | 15.1% |
| Sensitivity_max_qcs_2 | gap1.9 | 3 | 1120.9 [657.0, 1584.9] | 9394 | 46.7% | 15.1% |
| Sensitivity_max_qcs_3 | gap0 | 3 | 542.9 [284.2, 801.5] | 9540 | 25.3% | 15.2% |
| Sensitivity_max_qcs_3 | gap1.9 | 3 | 982.7 [534.6, 1430.9] | 9393 | 46.8% | 15.1% |
| Sensitivity_max_qcs_4 | gap0 | 3 | 542.9 [284.2, 801.5] | 9540 | 25.3% | 15.2% |
| Sensitivity_max_qcs_4 | gap1.9 | 3 | 982.7 [534.6, 1430.9] | 9393 | 46.8% | 15.1% |
| Sensitivity_peak_arrival | gap0 | 3 | 573.1 [455.2, 690.9] | 13545 | 36.4% | 21.8% |
| Sensitivity_peak_arrival | gap1.9 | 3 | 1108.2 [789.4, 1427.0] | 13372 | 67.0% | 21.7% |

`Sensitivity_max_qcs_3` and `_4` coincide with the baseline because the crane length rule caps this fleet at 3 QCs per ship; only `max_qcs = 2` binds. `Sensitivity_distance_1x` is the baseline by definition.

## Comparison with 2014 Alexandria observations

| Metric | Observed | gap0 | gap1.9 |
|---|---:|---:|---:|
| Mean ship service (min) | 946.1 | 542.9 | 982.7 |
| Throughput (TEU/week) | 9531 | 9540 | 9393 |
| Berth occupancy | 31.69% | 22.32% | 40.07% |
| QC utilisation | 38-41% | 25.3% | 46.8% |

Phase 6 selected `gap1.9` because it matches the observed mean ship service time within the +/-10% acceptance band on the training split, while `gap0` is about 42% low. Throughput is close in both gaps because at 25 trucks the terminal clears the fitted demand either way; it only drops when the fleet is severely undersized.

## Limitations

- Truck distances are ASSUMED (500/350/400 m) and truck speeds are BORROWED from the Taranto case; no Alexandria travel-time data are published.
- QC, truck and yard-crane utilization are whole-run busy minutes scaled by measured/run weeks (4/5), because resource state is accumulated without timestamps. They are warm-up-adjusted estimates, not exact post-warm-up integrals.
- Ships still in service when the 5-week horizon ends are excluded from service time, throughput, berth occupancy and utilization, so very slow configurations (e.g. 4 trucks) are measured on the ships they managed to finish.
- The non-productive gap is a calibrated scalar (1.9 min/move), not a measured breakdown/shift model.
- Dispatching policies (S3/S5) are not implemented; those rows carry no policy information.
- Phase 7 throughput is completed TEU of ships that started after warm-up, divided by the four measured weeks. It falls when capacity is too low to clear the demand (for example at 4 trucks) and is demand-limited at the baseline fleet.

## Reproduction

```
python scripts/run_phase7_experiments.py --full --workers 10
python scripts/write_phase7_report.py --suffix quick
```
