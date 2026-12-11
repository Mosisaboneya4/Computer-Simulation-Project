# Alexandria Container Terminal - Discrete-Event Simulation

A SimPy model of the Alexandria container terminal, built from the supplied
2014 ship log and the published Alexandria/Taranto papers. The model represents
the tandem line **ship -> berth -> quay crane -> yard truck -> yard crane** with
explicit blocking, then uses four-week, 30-replication experiments to test two
claims:

1. faster trucks barely raise yard throughput; and
2. integrated truck-crane scheduling matters.

The submission includes the model, tests, data pack, validation, experiments,
tables, figures, a Streamlit dashboard/animation, a 15-20 page report, a
presentation outline, and the peer-evaluation/contribution forms.

## Quick start

```bash
pip install -r requirements.txt

python run_all.py                 # full pipeline: experiments, analysis, report, dashboard
python run_all.py --quick         # 3-replication smoke run
python run_all.py --skip-experiments
                                  # regenerate analysis/report from existing tables
python run_all.py --no-dashboard  # skip the automatic GUI start
```

`run_all.py` writes everything under `reports/` and, unless `--no-dashboard` is
given, starts the Streamlit dashboard and opens **http://localhost:8501/** in the
default browser. The URL is also saved in `reports/dashboard_url.txt`. To run the
dashboard on its own, use `streamlit run dashboard/app.py`.

Phase 7 supports `--resume`, so
an interrupted experiment continues from its last checkpoint. On a two-core
machine the submitted **core design** is 21 scenarios x 30 replications = 630
runs; `--extended` adds the full truck sweep, the speed dose-response and the
gap-0 robustness check.

## What the model represents

- 3 berths, 5 pooled quay cranes (1-3 per ship, capped by ship length).
- 25 terminal tractors as one pooled fleet, dispatched by policy
  (`discharge_priority` baseline, `fifo` alternative).
- Yard split into import / export / other crane pools (6 / 2 / 8 servers).
- Concurrent discharge and load; the baseline prefetches export boxes into a
  quay buffer (`push`), while the integrated alternative makes the QC wait for
  the truck (`pull`).
- Dynamic pooled crane assignment (baseline) or a dedicated pair per ship
  (`reserve_at_berth`).
- KPIs: ship service and waiting time, throughput (TEU/week and containers/h),
  berth occupancy, QC/truck/yard-crane utilisation, QC blocked fraction and
  queue statistics, integrated exactly over the measured window.

## Validation headline (Phase 6, 30 seeds, replay of the 12 real ships)

| Metric | Observed | Gap 0 (mechanism only) | Gap 1.9 (calibrated) |
|---|---:|---:|---:|
| Mean ship operation time | 946.08 min | 550.22 (-41.84%) | **982.07 (+3.80%)** |
| Throughput | 9,531 TEU/week | 9,353.0 (-1.87%) | **8,727.2 (-8.43%)** |
| Berth occupancy | 31.69% | 21.43% | 35.68% |
| QC utilisation | 38-41% (PUB-SIM) | 25.16% | 43.76% |

The calibrated gap passes the +/-10% mean/throughput tolerance; the uncalibrated
model fails the mean-operation test. The gap is a **CALIBRATION** scalar, not a
measured physical delay, and it pushes QC utilisation above the published range
while net moves per busy hour fall below it. That mechanistic warning is kept
visible in the report rather than hidden.

## Final results at a glance (core design, 30 replications)

| Result | Value |
|---|---:|
| Baseline mean ship service | 1,038.3 min [984.8, 1,091.8] |
| Baseline throughput | 9,464 TEU/week |
| Saturation knee (within 2% of best observed mean) | 16 trucks |
| +30% truck speed (25 trucks) | 1,040.0 min (+1.7 min), throughput +0.4 TEU/week (n.s.) |
| Dedicated QC pair per ship | 1,196.6 min (+158.3 min vs baseline) |
| FIFO truck dispatch | 1,301.4 min (+263.1 min) |
| Pull handshake | 1,628.2 min (+589.9 min) |
| Minimum-cost tested feasible point | 20 trucks / 6 QCs, cost 50.0 units/week |
| Five-crane fallback | 25 trucks / 5 QCs, cost 52.0 units/week |

The 20-truck / 5-crane point misses the service band by only 0.4 min, inside the
95% interval, so the feasible/infeasible boundary is not a precise threshold.
The recommendation is conditional on the normalised cost ratio; the choice flips
near QC:truck = 4.8.

## Experiment design

- 5 simulated weeks per replication; the first week is warm-up; 4 measured weeks.
- 30 replications at the calibrated gap (1.9 min/move), common random numbers
  by replication; the extended design adds a 10-replication gap-0 check.
- 95% t-intervals, paired t-tests, Bonferroni-adjusted p-values, a quadratic
  response surface and a normalised cost/break-even analysis.
- Scenarios: baseline; truck sweep; dedicated crane assignment; +30% truck
  speed; FIFO and pull dispatch; truck-crane grid and QC counts 3/7; peak-demand
  stress; max-QC constraint.

The latest numbers, intervals and figures are in
[`reports/phase7_experiments.md`](reports/phase7_experiments.md) and
[`reports/final_report.md`](reports/final_report.md). Do not quote a number from
an old run: regenerate with `python run_all.py --skip-experiments`.

## Where the results are

| Document | Contents |
|---|---|
| [`reports/final_report.md`](reports/final_report.md) | **Main report** - problem, model, data, validation, experiments, recommendation, limitations |
| [`reports/final_report.html`](reports/final_report.html) | Self-contained printable version (open in a browser -> Print -> Save as PDF) |
| [`reports/phase6_validation.md`](reports/phase6_validation.md) | Calibration grid, holdout, per-ship comparison, Taranto cross-check, PASS/FAIL |
| [`reports/phase7_experiments.md`](reports/phase7_experiments.md) | Final experiments, CIs, truck knee, policy effects, response surface, cost analysis |
| [`reports/tables/`](reports/tables) | Per-replication data and every derived table |
| [`reports/figures/`](reports/figures) | Validation, input-fit and experiment figures |
| [`decisions.md`](decisions.md) | Append-only decision and limitation log |
| [`docs/`](docs) | Data sources, missing parameters, conceptual model, input modelling, toolkit log |
| [`docs/presentation_outline.md`](docs/presentation_outline.md) | 12-minute, 8-slide presentation plan and demo script |
| [`reports/presentation.html`](reports/presentation.html) | Printable 8-slide deck with speaker notes (press `n`) |
| [`docs/peer_evaluation.md`](docs/peer_evaluation.md) | Peer-evaluation form |
| [`docs/contributions.md`](docs/contributions.md) | Ownership plan and signature table |

## Data and provenance

Every parameter is tagged **REAL**, **PUB-PARAM**, **PUB-SIM**, **DERIVED**,
**BORROWED**, **ASSUMED** or **CALIBRATION**. The raw data are the
course-provided, non-personal 2014 Alexandria ship log; the papers are cited,
and their copyrighted PDFs are kept locally for verification but excluded from
the Git repository. Truck distances (500/350/400 m) and cost ratios are ASSUMED;
speeds are BORROWED from Taranto. The 1.9 min/move gap is a CALIBRATION.
See [`docs/data_sources.md`](docs/data_sources.md),
[`docs/missing_parameters.md`](docs/missing_parameters.md) and
[`docs/data_quality_note.md`](docs/data_quality_note.md).

## Group 6 toolkit

The Group 6 input-modelling toolkit was not available in this environment.
`src/terminal/toolkit_adapter.py` is a **clearly marked temporary fallback** for
confidence intervals, paired tests, batch means, Welch warm-up and replication
counts. Every call site goes through the adapter, so the real toolkit can replace
it without touching the analysis. The local issue record is **`LOCAL-G6-001`**
in [`docs/toolkit_issue_log.md`](docs/toolkit_issue_log.md); an external tracker
issue could not be filed because the Group 6 tracker was not supplied. The
submission does not claim that an external issue exists.

## Limitations (do not over-claim)

- Twelve ships in one week; the fitted distributions are descriptive, not a
  population model.
- The calibrated gap matches aggregate time but not the published QC busy
  fraction / net-moves range; the report treats this as a mechanistic warning.
- No Alexandria crane-assignment, tractor-GPS, yard-service or cost data.
- No breakdowns, shifts, weather, gate or rail constraints.
- Costs are normalised; only ratios and break-even points are interpretable.
- The project was not under Git during development. The repository carries no
  per-member commit history; per-member authorship is documented in the contribution
  table (signed at hand-in), not reconstructed from back-dated commits.
- Group 6 toolkit: no external tracker was available, so no external issue is claimed. Local record only: LOCAL-G6-001 (see docs/toolkit_issue_log.md and reports/toolkit_status.json).

## Tests

```bash
python -m pytest -q tests/
```

The suite covers resource capacities, conservation, Little's law, the
berth-occupancy identity, warm-up windows, seed reproducibility and the
non-inertness of each implemented policy.
