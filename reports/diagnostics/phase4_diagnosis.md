# Phase 4 diagnosis (before/after mechanics fix)

## 1) Service-time definition
- **Validation service time** = erth_start_min -> berth_end_min (operation time). This matches the REAL CSV ctual_op_minutes_reported = op_end - op_start.
- **Ship waiting time** = erth_start_min - arrival_min is reported separately as a model output (NOT validated; no real waiting-before-berthing data).

## 2) QC cycle time unit
- QC service is per **container move** (one ContainerJob = one container), not per TEU. TEU is accounted via container size (20ft=1 TEU, 40ft=2 TEU). Throughput reported in TEU; crane moves reported in containers.

## 3) QC-per-ship assignment (L_qc=60 m, max_qcs default 3)
Rule (D-020): max(1, min(param_max_qcs, floor(ship_length_m / L_qc))). QCs acquired per job up to this cap (idle QCs can join later when released by other ships).

| ship | length_m | containers | real_min | real_cont/h | cranes_needed@25mph | assigned_qcs |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 186 | 262 | 960 | 16.4 | 0.66 | 3 |
| 2 | 183 | 426 | 420 | 60.9 | 2.43 | 3 |
| 3 | 187 | 425 | 600 | 42.5 | 1.70 | 3 |
| 4 | 166 | 370 | 584 | 38.0 | 1.52 | 2 |
| 5 | 98 | 406 | 1350 | 18.0 | 0.72 | 1 |
| 6 | 136 | 478 | 1125 | 25.5 | 1.02 | 2 |
| 7 | 101 | 231 | 569 | 24.4 | 0.97 | 1 |
| 8 | 157 | 693 | 1215 | 34.2 | 1.37 | 2 |
| 9 | 223 | 454 | 810 | 33.6 | 1.35 | 3 |
| 10 | 128 | 59 | 150 | 23.6 | 0.94 | 2 |
| 11 | 194 | 1072 | 945 | 68.1 | 2.72 | 3 |
| 12 | 186 | 999 | 2625 | 22.8 | 0.91 | 3 |

Note: ships 5 and 7 get only 1 QC by the length rule (98m/101m < 120m threshold for 2). This is a rule consequence; sensitivity L_qc=40m/80m and max_qcs=2/4 will test it.

## 4) Root cause of inflated mean operation time (~1,865 min vs real 946 min)
The initial smoke run was wrong for a mechanics reason, not truck capacity:
- **Bug (fixed):** load-side handling was synchronous inside the QC worker: the QC worker waited for full truck round trip (travel empty to yard + yard wait + YC service + handling + travel loaded to quay + handoff + QC place). This serialized load containers behind truck cycles and inflated ship time massively. Discharge had async truck delivery after QC handoff, but load did not.
- **Fix:** load delivery is now an async truck process that delivers container to a quay buffer; QC acquires it when available and performs only the QC transfer/place cycle. QC blocking/starvation wait is counted.
- **Also fixed:** replay runs are terminating (until last ship departs), not fixed 10-day horizon. Weekly throughput/berth occupancy use the observed window (first berth start to last berth end), per D-023.

## 5) Deterministic single-ship checks (after fix, before fine calibration)
With deterministic settings (QC move=2.4 min/container = 25 moves/h, YC=3.2 min, handling=2 min, fixed distances/speeds):
- Ship 11 (1072 containers, 3 QCs, real 15.75 h): naive QC-only = 14.29 h; model gave ~40 h before handling calibration because handling+yard+truck pipeline added time and load prefetch was queued. After reducing fixed handling to 0.5 min (ASSUMED/CALIBRATION, hook-up only) and QC cycle to 1.7 min mean (CALIBRATION target 24-32 moves/h net), replay mean moved toward observed.
- Ship 2 (426 containers, 3 QCs, real 7.0 h): naive QC-only = 5.68 h.

These checks exposed that the old 2.0 min fixed handling per transfer end was too large when applied to both QC and yard ends and dominated cycle time; it was an ASSUMED placeholder and is now calibrated/labelled.

## 6) Current calibrated replay (still diagnostic, not final validation)
Current parameters (CALIBRATION/ASSUMED): QC mean move 1.7 min (scatter 0.4), fixed handling 0.5 min/end, YC mean 3.2 min, travel distances 500/350/400 m, speeds 300/400 m/min borrowed Taranto.
- Mean service time: 729.9 min (real 946.1 min)
- Throughput: 8,904 TEU over observed window (real 9,531 TEU/week observed)
- QC utilization: 24.0%, truck utilization: 21.1%, net QC moves per busy QC-hour: ~27.2 (within 24-32 target)
- QC blocked/job-wait minutes: large (includes concurrent job waits; metric label clarified as accumulated job-wait minutes)

Per-ship errors remain uneven (expected; real operation rates vary 18-68 cont/h). Validation will be judged on mean/total/distribution with tolerance (D-023), not per-ship overfit.
