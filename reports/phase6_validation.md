# Phase 6 validation

Validation uses the 12 real Alexandria ship records in `data/raw/` and a
30-seed replay of their exact arrival times and work content. The fixed
train/holdout split is ships 1-6 / 7-12. The calibrated gap is the
pre-specified **1.9 min/move**; it is selected on the training half and
reported on the holdout half, never re-fitted on the holdout.

## Calibration grid (30 seeds per gap)

| Gap (min/move) | Train mean (min) | Train error | Holdout mean (min) | Holdout error | All-ship mean (min) | All error |
|---:|---:|---:|---:|---:|---:|---:|
| 0.0 | 480.02 | -42.84% | 620.42 | -41.04% | 550.22 | -41.84% |
| 1.0 | 665.18 | -20.80% | 870.44 | -17.29% | 767.81 | -18.84% |
| 1.5 | 765.80 | -8.81% | 1,007.45 | -4.26% | 886.63 | -6.28% |
| 1.8 | 826.93 | -1.54% | 1,089.98 | +3.58% | 958.46 | +1.31% |
| 1.9 | 847.27 | +0.89% | 1,116.87 | +6.13% | 982.07 | +3.80% |
| 2.0 | 867.27 | +3.27% | 1,145.14 | +8.82% | 1,006.21 | +6.35% |
| 2.5 | 968.53 | +15.32% | 1,284.33 | +22.05% | 1,126.43 | +19.06% |
| 3.0 | 1,065.64 | +26.89% | 1,428.35 | +35.73% | 1,246.99 | +31.81% |

The selected gap is **1.9 min/move**. On the training half it gives a +0.89% mean error; on the holdout half it gives +6.13%. The gap is a **CALIBRATION** scalar, not a measured physical delay: it stands in for unmodelled non-productive time (breaks, stowage, hatch moves, shift changes) that the public data do not resolve.

## Acceptance tests against the observed week

Tolerance: +/-10% on mean ship operation time and +/-10% on weekly throughput.
The paired t-test compares the 12 real ship-level times with the 12
simulated ship-level means (30 seeds).

| Case | Mean operation (min) | Error | Throughput (TEU/wk) | Error | Paired t p | MAPE | QC util. | QC moves/busy h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| REAL | 946.08 | - | 9,531.0 | - | - | - | - | - |
| Gap 0 (uncalibrated) | 550.22 | -41.84% | 9,353.0 | -1.87% | 0.0137 | 38.76% | 25.16% | 27.28 |
| Gap 1.9 (calibrated) | 982.07 | +3.80% | 8,727.2 | -8.43% | 0.7970 | 36.70% | 43.76% | 14.64 |

**Verdict: PASS for the calibrated gap on the stated +/-10% mean/throughput tolerance.** Mean operation error is +3.80% (within tolerance); throughput error is -8.43% (within tolerance).

## Per-ship comparison

![Per-ship validation](figures/validation_per_ship.png)

| Ship | REAL (min) | Gap 0 mean (95% CI) | Gap 1.9 mean (95% CI) |
|---:|---:|---:|---:|
| 1 | 960.0 | 211.6 [210.2, 212.9] | 370.0 [368.8, 371.2] |
| 2 | 420.0 | 348.9 [347.2, 350.5] | 603.9 [602.6, 605.3] |
| 3 | 600.0 | 342.5 [341.1, 343.8] | 599.2 [597.9, 600.6] |
| 4 | 584.0 | 446.4 [444.9, 447.9] | 796.9 [794.9, 799.0] |
| 5 | 1350.0 | 970.7 [968.1, 973.3] | 1712.1 [1709.6, 1714.6] |
| 6 | 1125.0 | 560.1 [558.7, 561.6] | 1001.5 [1000.3, 1002.6] |
| 7 | 569.0 | 529.1 [527.5, 530.7] | 981.7 [979.6, 983.8] |
| 8 | 1215.0 | 800.7 [798.8, 802.7] | 1443.2 [1441.6, 1444.8] |
| 9 | 810.0 | 351.6 [350.5, 352.7] | 631.8 [630.5, 633.1] |
| 10 | 150.0 | 65.4 [65.2, 65.7] | 122.4 [122.1, 122.7] |
| 11 | 945.0 | 1018.8 [1015.8, 1021.7] | 1828.8 [1824.7, 1833.0] |
| 12 | 2625.0 | 956.8 [954.0, 959.5] | 1693.4 [1690.5, 1696.2] |

![ECDF](figures/validation_ecdf.png)

## Split robustness

| Split | Training mean (min) | Test mean (min) |
|---|---:|---:|
| Ships 1-6 train / 7-12 test | 847.27 | 1,116.87 |
| Ships 7-12 train / 1-6 test | 1,116.87 | 847.27 |

The seed-0 leave-one-out gap fit selected [1.0] on every excluded ship; the mean held-out absolute error is 29.56%. This is a supplementary diagnostic, not a replacement for the 30-seed fixed-split estimate.

## Mechanism warning: QC busy time and moves per hour

At gap 1.9 the replay gives **43.76%** QC utilization and **14.64 net moves per busy QC hour**. The published Alexandria simulation range is 38-41% working and 24-32 net moves/h. The calibration therefore matches the aggregate operation time while pushing utilization above the published band and net moves below it. That is a **mechanistic warning, not a pass**: the scalar may be absorbing a missing source of idle time rather than representing a real physical gap. The report carries this limitation into the conclusions and does not use the gap as evidence for a specific crane productivity claim.

## Taranto published-parameter cross-check

```text
Taranto Verification (30 seeded replications; cross-check only, not proof)
STT mean = 873.9 min (14.56 h), 95% CI half-width 1.2 min, min 868.2, max 881.9
Published: STT about 898 min (10 runs: 891-902); lower bound 792 min
QC utilization, simulated mean (published Maione Table 10): QC1 0.618 (0.610), QC2 0.618 (0.612), QC3 0.963 (0.992), QC4 0.963 (0.938)
Setup: QC1/QC2 unload 508 TEU (254 each); QC3/QC4 load 792 TEU (396 each); 5 trailers per QC;
  2 TEU per cycle and per trailer trip; speeds 300/400 m/min; YC1-YC7 modeled separately; no QC length rule or cap.
Distance is ASSUMED (500 m one way; not published); yard routing shares are an explicit abstraction.
```

The Taranto case is a **published-parameter cross-check**, not a second calibration and not evidence that the Alexandria model is correct. It shows that the same tandem-line logic, when fed another paper's parameters, lands near that paper's published cycle time without tuning Alexandria data.

## Files

- Calibration grid: `tables/phase6_calibration_30_seed.csv`
- Validation summary: `tables/phase6_summary.csv`
- Per-ship comparison: `tables/phase6_per_ship_comparison.csv`
- Reverse split: `tables/phase6_reverse_split_30_seed.csv`
- Leave-one-out (seed 0): `tables/phase6_leave_one_out_seed0_gap_fit.csv`
- Figures: `figures/validation_*.png`
