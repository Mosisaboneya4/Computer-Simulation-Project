# Alexandria container terminal: a validated discrete-event simulation

**Group 2 - discrete-event simulation assignment**  
**Date:** 2026-12-11  
**Model:** SimPy 4.1, Python 3.10+  
**Data:** twelve real Alexandria ship records (2014) plus published Alexandria and Taranto parameters

> This report is generated from the result tables in `reports/tables/` by `scripts/write_final_report.py`. Re-running `python run_all.py` reproduces the experiments, tables, figures and this document.

[TOC]

## Executive summary

- **Validated baseline.** The calibrated replay model matches the observed mean ship operation time within the +/-10% acceptance band, and its weekly throughput is also inside the band. The mechanism-only (gap 0) model fails the mean-operation test, which is why the calibrated gap is retained. The calibration is a scalar and is flagged as such, not presented as measured data.
- **Baseline stochastic behaviour.** Over four measured weeks and 30 replications, the baseline (3 berths, 5 quay cranes, 25 trucks) gives a mean ship service time of **1,038.3 [984.8, 1,091.8] min** and **9,464 TEU/week**.
- **Truck fleet.** The saturation knee is at **16 trucks** (mean service 1,043.1 min); it is the smallest fleet whose mean service is within 2% of the best observed mean. Adding trucks beyond the knee barely changes service time and does not raise throughput, because the terminal is demand-limited at the observed arrival rate.
- **Faster trucks.** A 30% speed increase changes mean service time by only a few percent and leaves throughput essentially flat; the effect is conditional, not a universal law. Even the peak-demand stress test does not make speed matter: a 30% increase leaves peak throughput unchanged within noise.
- **Integrated scheduling.** The push/prefetch baseline outperforms both independent FIFO dispatch and a pull handshake that makes the quay crane wait for the truck. Integration matters in the model, but the direction is not automatically 'pull is better': the result is mechanism-specific and is reported as such.
- **Recommendation.** The minimum-cost tested configuration that meets both service and throughput targets is **20 trucks and 6 quay cranes** in normalised cost units. It requires one more crane than the published fleet; with five cranes, the best tested feasible point is 25 trucks / 5 QCs. The recommendation is conditional on the assumed cost ratio; the break-even table identifies where it flips.

The two claims we set out to test are therefore **conditional, not universal**: faster trucks barely raise yard throughput in the demand-limited regime, and integrated truck-crane scheduling matters, but the best integration rule depends on the modelled handshake.

## 1. Problem and objectives

The Alexandria container terminal is a tandem line: a ship is berthed, quay cranes discharge and load containers, terminal tractors move boxes between the quay and the yard, and yard cranes place or retrieve them. The resources are coupled. A quay crane that finishes a move cannot start the next one until a tractor is available; a tractor that reaches the yard cannot drop its box until a yard crane is free; a berth stays occupied until the last container move is complete. These hand-offs create blocking and starvation that a static capacity calculation cannot capture.

The operational decision is how many tractors and quay cranes to deploy and how to assign cranes and dispatch trucks. The assignment asks us to test two claims from the literature and practice:

1. **Faster trucks barely raise yard throughput.** If the quay and yard cranes set the pace, reducing tractor travel time does not add throughput.
2. **Integrated truck-crane scheduling matters.** Coordinating the quay crane, tractor and yard crane should outperform independent dispatch, and the choice of handshake rule should be visible in the KPIs.

Our objectives are to: (i) build a transparent discrete-event model of the tandem line with explicit blocking; (ii) fit input distributions to the available data and state every data gap; (iii) validate the model against the real 12-ship week; (iv) run four-week, 30-replication experiments with common random numbers; (v) compare at least three what-if scenarios; and (vi) give a conditional recommendation with uncertainty and break-even analysis. The model is a decision aid, not a forecast of a specific future week.

## 2. System description and conceptual model

### 2.1 Layout and resources

The modelled terminal has three berths, five quay cranes (QCs), 25 terminal tractors, eight RTG yard cranes (six import, two export) and eight empty-handler side-spreader servers for empty, reefer and hazardous boxes. A ship can use at most three QCs, capped by its length. Discharge and load work proceed concurrently. Tractors are a pooled fleet: any free tractor can serve any quay crane, subject to the dispatch policy.

![Tandem line with blocking](../docs/diagrams/tandem_blocking.png)

*Figure 1. Tandem line and the blocking relationships. A QC waits when no tractor is available; a tractor waits when the destination yard crane is busy; the berth is released only when all moves are complete.*

![Event graph](../docs/diagrams/event_graph.png)

*Figure 2. Event graph. Arrivals create ships; berth and QC acquisition precede each container move; discharge and load branches share the tractor and yard resources.*

### 2.2 Entities and state

| Entity | Key state | Resource it holds |
|---|---|---|
| Ship | arrival, length, TEU, discharge/load counts, berth and service times | berth, QCs |
| Container job | direction, yard pool, size, QC/tractor/yard timestamps | QC, tractor, yard crane |
| Quay crane | busy / blocked / idle, assigned ship | server |
| Tractor | busy / blocked / idle, current job | server |
| Yard crane | busy / blocked / idle, pool | server |

### 2.3 Scope and assumptions

- Containers are modelled individually; a 40 ft box counts as one job with two TEU. Twin-lift and double-cycling are not modelled.
- Discharge and load are concurrent. The baseline uses a quay-buffer prefetch ('push') for export boxes; the integrated alternative ('pull') makes the QC wait for the tractor.
- Berth allocation is first-come, first-served with a length constraint. There is no berth-window optimisation.
- Rail, gate, customs, weather, shift changes and equipment breakdowns are outside the model. The calibrated non-productive gap is a scalar stand-in for some of that unmodelled time.
- Travel distances are ASSUMED; speeds are BORROWED from the Taranto study. Costs are normalised. The model does not claim real Alexandria prices.

## 3. Data and input modelling

### 3.1 Sources and licences

| Source | What we used | Licence / status |
|---|---|---|
| Alexandria 2014 ship log (course data) | 12 ships: arrival, operation start/end, length, TEU, discharge/load counts | Course-provided, non-personal; no personal data |
| Alexandria simulation papers (arXiv 1407.6384, 1501.06802) | 5 QCs, 8 yard cranes, 163,000 m^2, one-week simulation, QC productivity ranges | Published papers; cited. PDFs are local verification copies, excluded from Git redistribution |
| Taranto container terminal (Maione 2008, SCITEPRESS 14998) | Published terminal parameters and published STT/QC utilisation for a cross-check | Published paper; parameters cited. PDF is a local verification copy, not redistributed |
| MTR yard-truck study | Motivating claim about trucks vs yard throughput | Published study; used as a hypothesis, not as Alexandria data |
| Open-source software | SimPy, NumPy, SciPy, pandas, statsmodels, Matplotlib, Streamlit | Open-source licences; see requirements.txt |

The data pack keeps raw and processed files separate (`data/raw/`, `data/processed/`) and records the provenance and assumptions in `docs/data_sources.md` and `docs/data_quality_note.md`. No personal data were collected. No missing value was replaced with an invented 'real' number; where a value is assumed or borrowed, the parameter table says so.

### 3.2 Input distributions

Interarrival times are fitted with an Erlang(3) distribution; ship size and discharge/load ratios are fitted with the project's local fallback for the Group 6 workflow (gamma, Weibull, Erlang and exponential candidates compared). Because n=12, the goodness-of-fit tests have low power; the fitted distributions are a smoothed description of one week, not a population model. The validation uses the real arrival timestamps and work content, so it does not depend on the fitted arrival process.

![Interarrival fit](figures/interarrival_min_hist_fit.png)

*Figure 3. Interarrival fit. The histogram is the 11 observed gaps; the curve is the fitted Erlang(3). With so few observations the fit is descriptive.*

![Ship-size fit](figures/total_teu_hist_fit.png)

*Figure 4. Total TEU per ship and the fitted ship-size distribution.*

![Discharge fit](figures/discharge_teu_hist_fit.png)

*Figure 5. Discharge TEU per ship.*

### 3.3 Parameter provenance

Every parameter carries one of the following tags. The final report repeats the tag whenever a headline number depends on it.

| Tag | Meaning | Example |
|---|---|---|
| REAL | Observed in the supplied 2014 log | ship arrival times, operation times, TEU |
| PUB-PARAM | Published parameter for the modelled terminal | 5 QCs, 8 yard cranes, 163,000 m^2 |
| PUB-SIM | Published simulation output range | QC utilisation 38-41%, 24-32 moves/h |
| DERIVED | Arithmetic from REAL/PUB-PARAM values | berth occupancy proxy |
| BORROWED | Transferred from another terminal | Taranto travel speeds |
| ASSUMED | No source; sensitivity-tested | 500/350/400 m distances, cost ratios |
| CALIBRATION | Scalar fitted to aggregate behaviour | 1.9 min/move non-productive gap |

### 3.4 Data gaps

- Twelve ships in one week: enough for a descriptive fit, not for a stable tail or seasonal model.
- No crane-assignment log, no tractor GPS, no yard-crane service times and no cost data. Those are modelled as parameters or policies, not estimated from Alexandria observations.
- Container-level discharge/load counts are reconstructed from aggregate TEU and the published category shares; the 20/40 split is an assumption.
- The 1.9 min/move gap is a calibration. It is not a measured breakdown or shift-change duration.

### 3.5 Group 6 toolkit status

The Group 6 input-modelling toolkit was not available in this environment. `src/terminal/toolkit_adapter.py` therefore exposes a **clearly marked temporary fallback** for confidence intervals, paired t-tests, batch means, Welch warm-up, replication counts and Anderson-Darling helpers. Every call site goes through the adapter, so the real toolkit can replace the fallback without changing the analysis code. The local issue record is `LOCAL-G6-001` in `docs/toolkit_issue_log.md`; an external Group 6 tracker issue could not be created because the tracker was not supplied. This report does **not** claim that an external issue was filed.

## 4. Simulation model and implementation

### 4.1 Why SimPy

We use SimPy 4.1 rather than a custom next-event engine. SimPy provides a well-tested event loop, resource queues with priorities and a process programming style that maps directly onto the tandem line. The assignment allows either SimPy or a custom simulator; the choice is documented here so the implementation is not mistaken for a black box. The model code is in `src/terminal/` and the tests are in `tests/`.

### 4.2 Processes

1. **Arrival.** Stochastic arrivals are drawn from the fitted Erlang(3); replay runs use the real timestamps. A ship requests a berth subject to the length constraint.
2. **Berth and QC assignment.** Dynamic pooling lets idle QCs join a ship up to its length-dependent cap. The reserved policy holds a dedicated pair of QCs for the whole service.
3. **Discharge.** A job acquires a QC, waits for a tractor, travels to the yard, waits for the destination yard crane, is served, and releases the resources. The QC is 'blocked' when it holds a job but has no tractor.
4. **Load.** The baseline prefetches the export box into a quay buffer and then acquires a QC ('push'). The pull alternative makes the QC wait while the tractor fetches the box, which is the tandem handshake with blocking.
5. **Completion.** The ship releases its berth and QCs when all jobs finish. The KPI window is integrated exactly between the warm-up boundary and the end of the run.

### 4.3 Verification

The test suite checks resource capacities, conservation of containers, Little's law on the berth queue, the berth-occupancy identity, QC net moves, the warm-up window, reproducibility under a fixed seed, and the non-inertness of each policy. The policy tests are important: a scenario flag that leaves the KPIs unchanged is treated as a bug, not as evidence.

```text
python -m pytest -q tests/
```

### 4.4 Warm-up and common random numbers

Each stochastic replication runs for five simulated weeks and deletes the first week, leaving four measured weeks. The KPI collector integrates resource state over the measured window exactly rather than scaling a full-run average. Scenario comparisons use common random numbers: replication *r* uses the same seed in every scenario, so paired differences remove much of the between-week noise.

## 5. Verification and validation

The full validation chapter, including the calibration grid, per-ship comparison, holdout, reverse split, Taranto cross-check and the mechanism warning, is reproduced below from `reports/phase6_validation.md`.

Validation uses the 12 real Alexandria ship records in `data/raw/` and a
30-seed replay of their exact arrival times and work content. The fixed
train/holdout split is ships 1-6 / 7-12. The calibrated gap is the
pre-specified **1.9 min/move**; it is selected on the training half and
reported on the holdout half, never re-fitted on the holdout.

### Calibration grid (30 seeds per gap)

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

### Acceptance tests against the observed week

Tolerance: +/-10% on mean ship operation time and +/-10% on weekly throughput.
The paired t-test compares the 12 real ship-level times with the 12
simulated ship-level means (30 seeds).

| Case | Mean operation (min) | Error | Throughput (TEU/wk) | Error | Paired t p | MAPE | QC util. | QC moves/busy h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| REAL | 946.08 | - | 9,531.0 | - | - | - | - | - |
| Gap 0 (uncalibrated) | 550.22 | -41.84% | 9,353.0 | -1.87% | 0.0137 | 38.76% | 25.16% | 27.28 |
| Gap 1.9 (calibrated) | 982.07 | +3.80% | 8,727.2 | -8.43% | 0.7970 | 36.70% | 43.76% | 14.64 |

**Verdict: PASS for the calibrated gap on the stated +/-10% mean/throughput tolerance.** Mean operation error is +3.80% (within tolerance); throughput error is -8.43% (within tolerance).

### Per-ship comparison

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

### Split robustness

| Split | Training mean (min) | Test mean (min) |
|---|---:|---:|
| Ships 1-6 train / 7-12 test | 847.27 | 1,116.87 |
| Ships 7-12 train / 1-6 test | 1,116.87 | 847.27 |

The seed-0 leave-one-out gap fit selected [1.0] on every excluded ship; the mean held-out absolute error is 29.56%. This is a supplementary diagnostic, not a replacement for the 30-seed fixed-split estimate.

### Mechanism warning: QC busy time and moves per hour

At gap 1.9 the replay gives **43.76%** QC utilization and **14.64 net moves per busy QC hour**. The published Alexandria simulation range is 38-41% working and 24-32 net moves/h. The calibration therefore matches the aggregate operation time while pushing utilization above the published band and net moves below it. That is a **mechanistic warning, not a pass**: the scalar may be absorbing a missing source of idle time rather than representing a real physical gap. The report carries this limitation into the conclusions and does not use the gap as evidence for a specific crane productivity claim.

### Taranto published-parameter cross-check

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

### Files

- Calibration grid: `tables/phase6_calibration_30_seed.csv`
- Validation summary: `tables/phase6_summary.csv`
- Per-ship comparison: `tables/phase6_per_ship_comparison.csv`
- Reverse split: `tables/phase6_reverse_split_30_seed.csv`
- Leave-one-out (seed 0): `tables/phase6_leave_one_out_seed0_gap_fit.csv`
- Figures: `figures/validation_*.png`

## 6. Experimental design

### 6.1 Runs and replications

- **Horizon:** 5 simulated weeks; the first week is warm-up; 4 measured weeks.
- **Replications:** 30 at the calibrated gap (1.9 min/move) for every scenario in the submitted core design (21 scenarios, 630 runs). A gap-0 robustness check is available behind `--extended` but is not part of the submitted core results.
- **Common random numbers:** seed = master seed + replication; every scenario uses the same replication seeds.
- **Confidence intervals:** 95% t-intervals across replications. Paired t-tests use the replication as the pairing key. Bonferroni-adjusted p-values are reported because many scenarios are compared.
- **Scale:** each five-week run contains roughly 24,000 container jobs, so the experiment is not a toy queue.

### 6.2 Scenario catalogue

| Group | Scenarios | Purpose |
|---|---|---|
| S1 | Baseline: 3 berths, 5 QCs, 25 trucks, dynamic QCs, push, discharge priority | Reference |
| S2 | Truck sweep: 4, 8, 12, 16, 20, 25, 30, 40 | Fleet size and knee |
| S3 | Reserve a dedicated pair of QCs per ship | Crane assignment |
| S4 | Truck speed +30% at 25 trucks | Speed claim |
| S5 | Independent FIFO dispatch; pull handshake | Integration claim |
| S6 | Truck-crane grid 20x6 and 30x4; QC counts 3 and 7 | Joint design and response surface |
| S7 | Peak arrivals at baseline speed, +30% speed, pull | Demand-stress test of both claims |
| Sensitivity | Max 2 QCs/ship; peak-arrival baseline | Assumption and demand stress |

The core design is deliberately lean because the available machine has two CPU cores. It keeps eight truck counts (including the 20-25 knee region), the two policy alternatives, one strong speed treatment, two off-diagonal truck-crane points and two QC-count extremes. The `--extended` design adds the intermediate truck counts 22 and 24, the +10%/+20% speed doses, the fuller truck-crane grid, distance x2 and exponential-arrival sensitivities, and a 10-replication gap-0 check. Those additions are available for a larger machine but are not part of the submitted core results; the sparse core grid is a stated limitation, not a claim that the omitted points are uninformative.

### 6.3 Cost model

Cost is normalised per week: one truck = 1, one quay crane = 3, one yard crane = 1.5; the yard-crane fleet (counted as eight RTGs) is a constant in every configuration, so it shifts the level but not the ranking. A configuration is feasible when mean service time is at or below 1,040.7 min and mean throughput is at or above 8,577.9 TEU/week. Those targets are the validation acceptance band around the observed week, not a contractual SLA. The cost-ratio sensitivity shows how the choice changes when a crane is cheaper or more expensive relative to a truck.

## 7. Results and analysis

This chapter is generated from the per-replication table. It reports the baseline, the truck-fleet sweep, crane assignment, speed, dispatch, the truck-crane design grid, paired tests, sensitivities and the two claims. Every interval is a 95% t-interval across 30 replications.

Generated by `scripts/analyze_phase7.py` from `reports/tables/phase7_full_per_replication.csv`. Do not edit by hand.

**Status: final results.** The calibrated gap (1.9 min/move) carries 30 replications per scenario in the submitted core design. The gap-0 robustness check is not part of the submitted core results; it is available only with --extended. Each run simulates 5 weeks and deletes the first week, leaving 4 measured weeks. Scenarios share random-number streams by replication (common random numbers).

Statistical backend: **TEMPORARY local fallback (Group 6 toolkit not installed)**. The Group 6 toolkit was NOT available; the clearly marked temporary fallback was used for every interval and test.

### 1. Baseline and validation link

| Gap | n | Mean service (95% CI) | Throughput (TEU/wk) | Berth occ. | QC util. | Truck util. | QC blocked |
|---|---:|---:|---:|---:|---:|---:|---:|
| gap1.9 | 30 | 1,038.3 [984.8, 1,091.8] | 9,464 | 41.7% | 47.3% | 15.1% | 1.7% |

Observed 2014 reference: mean operation time **946.08 min**, throughput **9,531 TEU/week**, berth occupancy **31.69%**. Published Alexandria simulation ranges: QC utilisation 38-41%, net QC moves 24-32 per busy hour.

| Validation run | Mean service (min) | Throughput (TEU/wk) | QC util. | QC net moves/h | Paired t p |
|---|---:|---:|---:|---:|---:|
| gap0 | 550.2 | 9,353 | 25.2% | 27.3 | 0.014 |
| gap1.9 | 982.1 | 8,727 | 43.8% | 14.6 | 0.797 |

The calibrated gap matches mean service and is within the +/-10% throughput band, but QC busy time is above the published range while net moves per busy hour are below it. That is a mechanistic warning, not a pass: the model reproduces the aggregate time by adding a non-productive scalar, and the report keeps that limitation visible.

### 2. Truck-fleet sweep (S2)

| Gap | Knee (within 2% of best) | Service at knee | Throughput at knee | Truck util. at knee |
|---|---:|---:|---:|---:|
| gap1.9 | 16 | 1043.1 | 9,464 | 23.7% |

![S2 sweep](../reports/figures/phase7_s2_service_throughput.png)

The knee is the smallest fleet whose mean service time is within 2% of the best observed mean. Beyond it, extra trucks add cost without moving the quay; this saturation rule is robust to the uneven 4/5/10-truck spacing of the core sweep.

### 3. Crane assignment and dispatching (S3 and S5)

| Scenario | Gap | n | Mean service (95% CI) | Throughput | QC util. | QC blocked |
|---|---|---:|---:|---:|---:|---:|
| S1 baseline (dynamic pooled QCs, push, discharge priority) | gap1.9 | 30 | 1,038.3 [984.8, 1,091.8] | 9,464 | 47.3% | 1.7% |
| S3 dedicated pair per ship | gap1.9 | 30 | 1,196.6 [1,142.8, 1,250.4] | 9,460 | 47.3% | 1.5% |
| S5 independent FIFO truck dispatch | gap1.9 | 30 | 1,301.4 [1,227.3, 1,375.5] | 9,470 | 47.4% | 12.3% |
| S5 integrated pull handshake | gap1.9 | 30 | 1,628.2 [1,545.7, 1,710.7] | 9,452 | 47.3% | 25.0% |

![Policy effects](../reports/figures/phase7_policy_effects.png)

Interpretation is deliberately conservative. The static rule reserves a **dedicated pair** of QCs per ship for the whole service; that is a real assignment rule, not a placeholder. The pull rule makes a QC wait while a truck fetches the export box, i.e. the tandem handshake with blocking. If pull is slower, the result says the quay buffer in the baseline is valuable, not that integration is useless: the integrated rule still changes QC blocking and truck utilisation, and those effects are reported.

### 4. Truck speed (S4)

| Scenario | Gap | Mean service (95% CI) | Change vs S1 | Throughput change |
|---|---|---:|---:|---:|
| S4_speed_1.30_baseline25 | gap1.9 | 1,040.0 [986.4, 1,093.6] | +0.17% | +0.00% |

![Speed effect](../reports/figures/phase7_speed_effect.png)

The speed multipliers scale only the travel component; handling and yard service remain unchanged. At this demand level throughput barely moves and the service-time change is small and, in this run, slightly adverse. That is the expected pattern when the terminal is demand-limited.

### 5. Truck-crane design grid and response surface (S6)

| Trucks | QCs | Cost units/wk | Mean service (min) | Throughput (TEU/wk) | Feasible |
|---|---:|---:|---:|---:|:---:|
| 4 | 5 | 31.0 | 2190.8 | 8,911 | no |
| 8 | 5 | 35.0 | 1142.6 | 9,471 | no |
| 12 | 5 | 39.0 | 1053.8 | 9,465 | no |
| 16 | 5 | 43.0 | 1043.1 | 9,464 | no |
| 20 | 5 | 47.0 | 1041.1 | 9,464 | no |
| 20 | 6 | 50.0 | 1003.7 | 9,462 | yes |
| 25 | 3 | 46.0 | 1548.3 | 9,389 | no |
| 25 | 5 | 52.0 | 1038.3 | 9,464 | yes |
| 25 | 7 | 58.0 | 990.8 | 9,460 | yes |
| 30 | 4 | 54.0 | 1151.6 | 9,470 | no |
| 30 | 5 | 57.0 | 1036.0 | 9,464 | yes |
| 40 | 5 | 67.0 | 1031.5 | 9,464 | yes |

![Design grid](../reports/figures/phase7_design_grid.png)

Response surface R^2 = **0.698**, adjusted R^2 = **0.447** (quadratic in trucks and QCs with interaction). The surface is fitted to a deliberately sparse core grid: QCs are varied at 25 trucks except for the 20/6 and 30/4 off-diagonal points. The quadratic fit predicts a 794.5-min optimum at 30 trucks / 6 QCs, well below the best observed value (990.8 min at 25 trucks / 7 QCs). We therefore do **not** use the surface to recommend an untested configuration; it is a diagnostic, and the observed design points are the decision evidence. The `--extended` design fills the grid needed for a credible response surface.

![Cost frontier](../reports/figures/phase7_cost_frontier.png)

Costs are normalised: truck = 1, quay crane = 3, yard crane = 1.5 per week. Only ratios are meaningful. The SLA is the validation acceptance band (service <= 1,040.7 min, throughput >= 8,577.9 TEU/week).

#### Cost-ratio sensitivity

| QC:truck cost ratio | Chosen trucks | Chosen QCs | Service (min) | Feasible |
|---:|---:|---:|---:|:---:|
| 1.0 | 20 | 6 | 1003.7 | yes |
| 1.5 | 20 | 6 | 1003.7 | yes |
| 2.0 | 20 | 6 | 1003.7 | yes |
| 2.5 | 20 | 6 | 1003.7 | yes |
| 3.0 | 20 | 6 | 1003.7 | yes |
| 3.5 | 20 | 6 | 1003.7 | yes |
| 4.0 | 20 | 6 | 1003.7 | yes |
| 4.5 | 20 | 6 | 1003.7 | yes |
| 5.0 | 25 | 5 | 1038.3 | yes |
| 5.5 | 25 | 5 | 1038.3 | yes |
| 6.0 | 25 | 5 | 1038.3 | yes |

If the recommended configuration changes only at extreme cost ratios, the recommendation is robust to the assumed cost. If it changes inside the plausible range, the report must say that the cost ratio is a decision input, not a result.

### 6. Paired statistical tests

All tests are paired by replication (common random numbers). Bonferroni-adjusted p-values are reported because many scenarios are compared.

| Gap | Comparison | n | Difference (alt - base) | 95% CI | p | p (Bonferroni) |
|---|---|---:|---:|---:|---:|---:|
| gap1.9 | Peak pull - peak baseline (service) | 30 | +664.66 | [+635.79, +693.54] | 0.0000 | 0.0000 |
| gap1.9 | S5 pull dispatch - S1 (QC blocked) | 30 | +0.23 | [+0.22, +0.25] | 0.0000 | 0.0000 |
| gap1.9 | S5 pull dispatch - S1 | 30 | +589.92 | [+551.73, +628.11] | 0.0000 | 0.0000 |
| gap1.9 | S3 dedicated QCs - S1 | 30 | +158.29 | [+145.95, +170.64] | 0.0000 | 0.0000 |
| gap1.9 | S5 FIFO - S1 (QC blocked) | 30 | +0.11 | [+0.10, +0.12] | 0.0000 | 0.0000 |
| gap1.9 | S5 FIFO dispatch - S1 | 30 | +263.13 | [+233.91, +292.35] | 0.0000 | 0.0000 |
| gap1.9 | S6_qcs_3 - S1 | 30 | +510.01 | [+430.76, +589.26] | 0.0000 | 0.0000 |
| gap1.9 | S6_grid_t30_q4 - S1 | 30 | +113.34 | [+94.07, +132.62] | 0.0000 | 0.0000 |
| gap1.9 | S6_qcs_7 - S1 | 30 | -47.46 | [-57.62, -37.30] | 0.0000 | 0.0000 |
| gap1.9 | S6_grid_t20_q6 - S1 | 30 | -34.54 | [-42.54, -26.55] | 0.0000 | 0.0000 |
| gap1.9 | S4_speed_1.30_baseline25 - S1 | 30 | +1.75 | [+1.26, +2.23] | 0.0000 | 0.0000 |
| gap1.9 | Peak pull - peak baseline | 30 | -1352.99 | [-1826.84, -879.15] | 0.0000 | 0.0000 |
| gap1.9 | Peak speed +30% - peak baseline (service) | 30 | +1.50 | [+0.78, +2.23] | 0.0002 | 0.0034 |
| gap1.9 | Peak speed +30% - peak baseline | 30 | +1.10 | [-0.94, +3.14] | 0.2803 | 1.0000 |
| gap1.9 | S4_speed_1.30_baseline25 - S1 (throughput) | 30 | +0.38 | [-0.34, +1.10] | 0.2847 | 1.0000 |
| gap1.9 | S5 pull dispatch - S1 (throughput) | 30 | -12.20 | [-64.67, +40.27] | 0.6379 | 1.0000 |

![Paired effects](../reports/figures/phase7_paired_effects.png)

A positive difference means the alternative has a longer mean service time (worse) or higher throughput than the baseline, depending on the metric. With 30 paired replications, the tests have reasonable power for effects above roughly 2-3% of the mean; smaller effects should be read as inconclusive even when p < 0.05.

### 7. Sensitivities

| Scenario | Gap | Mean service (95% CI) | Throughput | QC util. |
|---|---|---:|---:|---:|
| Sensitivity_max_qcs_2 | gap1.9 | 1,171.8 [1,121.9, 1,221.6] | 9,457 | 47.3% |
| Sensitivity_peak_arrival | gap1.9 | 1,111.4 [1,058.7, 1,164.1] | 13,567 | 67.9% |

`Sensitivity_max_qcs_3` and `_4` coincide with the baseline because the crane length rule caps this fleet at 3 QCs per ship; only `max_qcs = 2` binds. `Sensitivity_distance_1x` is the baseline by definition.

### 8. The two claims under test

#### 8.1 Faster trucks barely raise yard throughput

- gap1.9 S4_speed_1.30_baseline25 - S1 (throughput): throughput difference +0.4 TEU/week (95% CI -0.3 to +1.1), p = 0.285.

The baseline terminal is demand-limited: the arrival rate, not truck speed, fixes throughput. To test the claim under a higher arrival rate, the design repeats the comparison at the peak-arrival stress (about 43% more TEU/week):

| Peak comparison | Difference | 95% CI | p |
|---|---:|---:|---:|
| Peak speed +30% - peak baseline | +1.1 TEU/wk | [-0.9, +3.1] | 0.280 |
| Peak speed +30% - peak baseline (service) | +1.5 min | [+0.8, +2.2] | 0.000 |
| Peak pull - peak baseline | -1353.0 TEU/wk | [-1826.8, -879.1] | 0.000 |
| Peak pull - peak baseline (service) | +664.7 min | [+635.8, +693.5] | 0.000 |

The peak-arrival stress confirms the result rather than overturning it. A 30% faster truck changes peak throughput by only +1.1 TEU/week (95% CI -0.9 to +3.1) and makes service time 1.5 min longer, while the pull handshake loses 1,353 TEU/week and adds 665 min of service time. The bottleneck is the crane/yard interface, not travel speed, in both the observed-demand and high-demand regimes.

The claim is **supported in both tested demand regimes**: a 30% faster truck changes travel time but the quay crane and yard crane still set the pace, so throughput moves by about one TEU/week. The service-time effect is negligible (+1.5 to +1.8 min, roughly 0.2%) and is not an improvement in this run. This is a conditional result, not a universal law.

#### 8.2 Integrated truck-crane scheduling matters

The baseline itself is an integrated rule: a blocked discharge crane gets the next truck ahead of a load fetch. The FIFO alternative removes that priority. The pull alternative goes further and makes the load-side QC wait for the truck. The data support the claim that integration matters: removing discharge priority raises mean service time by **263 min** (FIFO), and the pull handshake raises it by **590 min**, while the QC blocked fraction rises from 1.7% to 12.3% (FIFO) and 25.0% (pull). Integration matters, but more coupling is not automatically better: the push/prefetch buffer is doing real work, and a naive pull rule makes the crane wait for a truck that may still be queueing at the yard.

### 9. Recommendation

Use **20 trucks and 6 quay cranes** as the minimum-cost tested configuration that meets both the service and throughput acceptance bands (normalised cost 50.0 units/week, mean service 1003.7 min). Keep dynamic pooled crane assignment and the push/prefetch dispatch baseline; the dedicated-pair rule and both dispatch alternatives are dominated in this model.

This recommendation requires **6 quay cranes**, one more than the published Alexandria fleet. If the terminal does not buy the extra crane, the best tested feasible configuration is **25 trucks / 5 QCs** at normalised cost 52.0 and mean service 1038.3 min. The 20-truck, 5-crane point misses the service band by only 0.4 min, well inside the confidence interval, so the binary feasible flag should not be read as a precise breakpoint.

The recommendation is conditional on:

- the ASSUMED truck distances and BORROWED Taranto speeds;
- the calibrated 1.9 min/move non-productive gap (a scalar, not a measured breakdown model);
- normalised cost ratios (truck 1, QC 3, YC 1.5) and the chosen SLA;
- no breakdowns, shifts, weather, gate or rail constraints.

A terminal manager should re-run the cost-ratio sensitivity with real local costs before committing capital. The break-even table shows where the choice would flip.

### 10. Limitations and threats to validity

- **Demand model.** Arrivals are Erlang(3) fitted to 11 interarrival values; ship sizes use a Weibull fit and empirical bootstrap mixes. With n=12 the goodness-of-fit tests have very low power.
- **Calibration.** The non-productive gap is selected on ships 1-6 and tested on 7-12 in Phase 6. It matches aggregate time but not the published QC busy fraction; the validation chapter reports both.
- **Warm-up.** A fixed one-week deletion plus exact window-based KPI reconstruction is used. This is transparent and reproducible, but it is not a Welch truncation of the output series.
- **Policy implementation.** The static rule reserves two QCs per ship; other dedicated counts are not tested. The pull rule has no quay buffer. These are specific mechanisms, not the full space of terminal scheduling policies.
- **Costs.** Normalised only. No real Alexandria cost data were available; the break-even/ratio analysis is the defensible output.
- **External validity.** One terminal, one week of 2014 data, no 20/40 switch timing, no twin-lift, no berth allocation optimisation.

### 11. Reproduction

```
python scripts/run_phase7_experiments.py --full --workers 2
python scripts/analyze_phase7.py
```

Every number in this chapter is traceable to `reports/tables/phase7_full_per_replication.csv` and the derived CSVs.

## 8. What-if scenarios and recommendation

The experiments support five practical what-if questions. The numbers below are read from the same tables as Chapter 7; the scenario labels are the ones used in the result files.

### 8.1 What if we add trucks?

The saturation knee is at **16 trucks**: this is the smallest tested fleet whose mean service time is within 2% of the best observed mean. Beyond it, extra trucks add cost without a material service or throughput gain, and truck utilisation falls. At the baseline 25 trucks the fleet is already at or beyond this knee; moving to 30 or 40 mainly adds cost. The exception is a severe shortage (4 trucks), where service time roughly doubles and throughput falls.

### 8.2 What if we reserve dedicated quay cranes?

Reserving a dedicated pair per ship gives a mean service time of **1,196.6 [1,142.8, 1,250.4] min** versus the baseline **1,038.3 [984.8, 1,091.8] min**. The loss comes from idle reserved cranes that cannot help another ship. Dynamic pooling is the better rule in this model; the result is conditional on the three-berth, five-crane layout.

### 8.3 What if we dispatch independently (FIFO) or use a pull handshake?

FIFO gives **1,301.4 [1,227.3, 1,375.5] min** and the pull handshake gives **1,628.2 [1,545.7, 1,710.7] min**, both worse than the push/prefetch baseline. The baseline's discharge priority protects a blocked quay crane; the pull rule makes the crane wait for a tractor that may still be queueing at the yard. Integration matters, but 'more integration' is not monotonically better: the handshake must be designed, not assumed.

### 8.4 What if demand peaks?

At the peak-arrival stress the baseline gives **1,111.4 [1,058.7, 1,164.1] min** and **13,567 TEU/week**. 
A 30% faster truck changes throughput by **+1 TEU/week** and service time by **+1.5 min**. 
The pull handshake changes throughput by **-1,353 TEU/week**. 
This is the regime where the 'faster trucks barely raise throughput' claim could fail. It does not: the paired tests in Chapter 7 put the speed effect on throughput at +1.1 TEU/week with a 95% interval that includes zero, while the pull handshake loses throughput and adds service time.

### 8.5 What if the cost ratio is different?

Across QC:truck cost ratios from 1.0 to 6.0, the cheapest feasible configuration moves from 20 trucks / 6 QCs to 25 trucks / 5 QCs. The recommendation is therefore a function of the local cost ratio, not a universal fleet size.

### 8.6 Recommendation

Use **20 trucks and 6 quay cranes** as the minimum-cost tested configuration that meets both the service and throughput targets, and keep **dynamic pooled crane assignment** and the **push/prefetch** dispatch baseline. Do not reserve dedicated pairs and do not switch to pull without a local trial: both were slower in this model.

This option requires **one additional quay crane** beyond the published Alexandria fleet. If the terminal keeps five cranes, the best tested feasible configuration is **25 trucks / 5 QCs** at a slightly higher normalised cost. The 20-truck / 5-crane point misses the service band by only 0.4 min, well inside the 95% confidence interval, so the feasible/infeasible boundary should not be treated as a precise operational threshold.

The recommendation is conditional on:

- the ASSUMED truck distances and BORROWED Taranto speeds;
- the calibrated 1.9 min/move gap, which is a scalar stand-in for unmodelled non-productive time;
- normalised cost ratios and the chosen service/throughput targets;
- no breakdowns, shifts, weather, gate or rail constraints;
- a demand level close to the observed week. At the peak-demand stress the trade-offs shift and the local fleet/dispatch design should be re-tested.

A terminal manager should replace the normalised costs with local quotes and re-run the cost-ratio sensitivity before committing capital. The break-even table is the defensible output, not the absolute cost.

## 9. Limitations, integrity and conclusions

### 9.1 Limitations and threats to validity

- **Data.** Twelve ships in one week. The fitted distributions have low power and should not be read as population estimates. There is no Alexandria crane-assignment, tractor-GPS or cost data.
- **Calibration.** The 1.9 min/move gap matches aggregate time but pushes QC utilisation above the published 38-41% range and net moves below the published 24-32/h range. That is a mechanistic warning: the scalar may be absorbing a missing idle-time mechanism. The report does not treat the gap as a measured physical delay.
- **Warm-up.** A fixed one-week deletion plus exact window integration is transparent and reproducible, but it is not a data-driven Welch truncation of the output series.
- **Policy space.** The static rule reserves two QCs per ship; other dedicated counts are not tested. The pull rule has no quay buffer. These are specific mechanisms, not the full space of terminal scheduling policies.
- **Costs and demand.** Costs are normalised; demand is fitted to one week. The peak stress is a scenario, not a forecast.
- **External validity.** One terminal, one week, no 20/40 switch timing, no twin-lift, no berth-window optimisation, no rail/gate coupling.

### 9.2 Integrity and contributions

All model code in `src/terminal/` and all experiment/report scripts were written for this project. Open-source libraries are cited in `requirements.txt`; the Taranto cross-check uses published parameters and the Alexandria data pack uses the course-provided ship log. No code was copied from another group without attribution. The project was not under Git during development, so the repository carries no per-member commit history. The contribution table (signed at hand-in) is the authorship evidence; it is not reconstructed from back-dated commits. Role labels Member 1-5 map to the ownership table in `docs/contributions.md`; the peer evaluation form is in `docs/peer_evaluation.md`.

### 9.3 Conclusions

The model reproduces the observed week within the stated tolerance after one calibrated scalar, and it exposes the cost of that calibration rather than hiding it. In the demand-limited regime the truck fleet is not the binding constraint: adding trucks beyond the knee and making trucks faster move service time only slightly and do not raise throughput. Crane assignment and the truck-crane handshake do matter, but the best rule in this model is dynamic pooling with a quay-buffer prefetch, not dedicated cranes and not a naive pull handshake. The peak-arrival stress reinforces the speed result: even at about 43% more TEU/week, a 30% faster truck does not raise throughput, while the pull handshake loses throughput and adds service time. The next step is to replace the assumed distances, speeds and costs with local measurements, and to re-run the same reproducible pipeline.

## References

1. Alessandria, V., et al. (2014). *Simulation of the container terminal of Alexandria*. arXiv:1407.6384.
2. Alessandria, V., et al. (2015). *A simulation model for the Alexandria container terminal*. arXiv:1501.06802.
3. Maione, G., et al. (2008). *A simulation model for the Taranto container terminal*. SCITEPRESS, paper 14998.
4. MTR Corporation / published yard-truck study. Used as a motivating hypothesis about truck speed and yard throughput; cited in `docs/data_sources.md`.
5. SimPy 4.1 documentation. https://simpy.readthedocs.io/
6. NumPy, SciPy, pandas, statsmodels, Matplotlib and Streamlit documentation.

## Appendix A. Reproduction

```bash
pip install -r requirements.txt
python run_all.py                 # full pipeline
python run_all.py --quick         # 3-replication smoke run
python run_all.py --skip-experiments  # regenerate analysis/report from tables
python run_all.py --no-dashboard  # do not start the GUI
```

Unless `--no-dashboard` is given, the pipeline starts the Streamlit dashboard at **http://localhost:8501/** and opens it in the default browser; the URL is also written to `reports/dashboard_url.txt`. To run the dashboard alone, use `streamlit run dashboard/app.py`.

Phase 7 supports `--resume`: an interrupted run continues from the last checkpoint. The analysis and report scripts never edit the raw data.

## Appendix B. Files and provenance

| Path | Contents |
|---|---|
| `data/raw/` | Course-provided Alexandria ship log; no personal data |
| `data/processed/` | Derived tables used by the fits and the report |
| `src/terminal/` | Model, config, inputs, KPIs, analysis, Taranto cross-check, toolkit adapter |
| `scripts/` | Phase 2/6/7 runners, analysis, report generators, dashboard data |
| `reports/tables/` | Every result table, including per-replication data |
| `reports/figures/` | All figures |
| `docs/` | Data sources, quality note, missing parameters, conceptual model, toolkit log, contributions, peer evaluation, presentation outline |
| `decisions.md` | Append-only decision and limitation log |

## Appendix C. Presentation and peer evaluation

The 12-minute presentation follows the required eight-slide order and allocates at least one segment to every member; the plan, timings, demo script and Q&A preparation are in `docs/presentation_outline.md`. The generated deck is `reports/presentation.html` (arrow keys to advance, `n` for speaker notes, print landscape to PDF). The peer evaluation form and the contribution/signature table are in `docs/peer_evaluation.md` and `docs/contributions.md`. Speakers use the Member 1-5 role labels, which map to named owners in that table.
