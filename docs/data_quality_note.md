# Data quality note (Phase 1)

## What is real (usable as validation targets)

Only the Alexandria ship-visit observations are REAL validation targets:
- 12 ship visits, 2014-03-03 04:00 to 2014-03-11 11:00 (`data/raw/alexandria_ships_2014.csv`).
- Per-ship operation start/end, ship length, discharge/load 20ft+40ft+TEU, total TEU.
- Weekly total 9,531 TEU and 11,353 actual operation minutes (both checked; see `data/processed/alexandria_verification.md`).
- Annual throughput ~500,000 TEU/year (ALX-2) is consistent with the observed week (9,615 TEU/week derived).

Everything validated in Phase 6 must be compared against these REAL values (or values derived directly from them, with the derivation stated).

## What is published simulation output (PUB-SIM) - NOT ground truth

- ALX-1 Table II "paper model minutes" (total 6,403). This is the authors' Flexsim output, not observed data. Our baseline must target actual times, not model minutes.
- ALX-2 QC/YC working %, net moves/hour, throughput, queue/wait figures (Tables 2-5, Fig. 6). These are the authors' simulation outputs. Use only as secondary reference/calibration targets, labeled PUB-SIM.
- Taranto STT/utilization/wait/queue results (Tables 8-10, mean STT 898 min). Simulation outputs; cross-check only.
- The "54% reduction" claim is inconsistent with the paper's own totals (actual reduction 43.6%). Neither value is our validation target.

## What is published parameter/assumption (PUB-PARAM)

- Alexandria layout/berth ranges (berths read visually from ALX-2 Fig. 5), FCFS rule, equipment-homogeneity assumption.
- Taranto cycle-time triangular parameters, resource counts/assignments, speeds, priorities, 1300-TEU scenario. These are usable as published parameters but are not fitted to raw observed samples.

## What is derived by us (DERIVED)

- TEU identity checks, totals, interarrival times, CV, berth-occupancy proxies, 500k/52 consistency, QC/YC mean cycle conversions. All reproducible from raw data (see verification script notes).

## What is assumed / missing (blocks or limits modeling)

Critical gaps (must be handled explicitly; see `docs/missing_parameters.md`):
- No real arrival-before-berthing/waiting-time data. Operation timestamps only.
- No Alexandria crane/truck cycle-time distributions or step times.
- No truck travel distances/speeds, yard coordinates, QC-berth assignment, yard block assignment rules.
- No cost data for trucks/cranes.
- No MTR yard-truck study (source of "faster trucks" claim).
- Small sample for fitting: 12 ships / 11 interarrivals only; any goodness-of-fit test has very low power.

## Data-integrity issues to carry forward

1. **Ship 1 end time inferred** (paper shows "08:00 M"; CSV uses 20:00 = 960 min). Flagged in cleaned CSV.
2. **ALX-1 totals row container-count typo** (paper totals 2239/3696 do not satisfy TEU identity; row sums 2219/3656 do). Use TEU columns.
3. **ALX-1 vs ALX-2 yard names incompatible** (no mapping). Do not merge.
4. **Fig. 6 QC waiting values approximate** (chart units not stated). Never use as precise numbers.
5. **Taranto "validation" is weak** (only bounds check). We will not copy that standard; we will use REAL Alexandria data for validation and Taranto as a cross-check.
6. **Distribution fitting risk:** Taranto triangulars are published parameters - generating samples from them and fitting back would be circular. Forbidden.

## Implication for the project

- Validation (Phase 6) will be narrow but honest: per-ship operation time, total weekly TEU, and berth-occupancy proxy against 12 REAL ships. n=12 limits statistical power; confidence intervals and paired tests must state n.
- Input modeling (Phase 2) can fit distributions only to interarrival times (n=11) and ship size/TEU components (n=12), with explicit low-power caveats.
- Alexandria service mechanics will require calibration (labeled) to PUB-SIM move-rate ranges, not fitting to real cycle-time data.
