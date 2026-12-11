# Missing parameters and proposed handling (Phase 1 - requires confirmation)

No values below are invented. Each item is marked MISSING/ASSUMED and needs your decision before implementation.

## M1. Real arrival process before berthing / ship waiting times
- **Missing:** Arrival-to-berth timestamps, queue/waiting time before berthing. CSV has operation start/end only.
- **Impact:** KPI "ship waiting time (waiting + operation)" cannot be fully validated against real data.
- **Proposed handling:** Define `service_time = actual operation time` (REAL, from CSV) as the primary validation KPI. For simulation-generated arrivals (4-week runs), model `arrival -> berth queue (FCFS, 3 berths) -> operation` and report waiting time as **SIMULATED ONLY (not validated)**. State this limitation in report.
- **Need from you:** Confirm this definition.

## M2. Ship arrival distribution for 4-week stochastic runs
- **Missing:** Only 11 interarrival values (start-to-start) from one week.
- **Impact:** Distribution fit has very low power; 4-week horizon requires generating arrivals beyond observed week.
- **Proposed handling:** Fit candidate distributions to the 11 real start-to-start interarrivals (exponential, Erlang/gamma, Weibull, lognormal). Report KS/AD/chi-square/AIC with explicit small-sample caveat (n=11). Use CV≈0.53 as evidence to compare exponential vs Erlang/gamma; select by AIC + plausibility, but document uncertainty. For validation replay, use actual timestamps. For 4-week experiments, generate from the selected fitted distribution and label as "generated from distribution fitted to 11 observed interarrivals".
- **Need from you:** Confirm; also confirm whether "interarrival" should mean start-to-start (available) or arrival-to-arrival (unavailable).

## M3. Ship size / workload distribution
- **Missing:** Only 12 ship records; no broader size distribution.
- **Impact:** Low-power fit; need joint handling of discharge/load/total TEU.
- **Proposed handling:** Fit total TEU (and optionally discharge fraction) using the 12 ships; show histograms/QQ/AIC with small-sample caveat. For 4-week runs, sample ship total TEU from fitted distribution and split into discharge/load using either sampled empirical ratio or a fitted/simple bounded distribution (to be justified). Preserve 20/40ft split only if needed; default to TEU-level moves.
- **Need from you:** Confirm TEU-level modeling is sufficient (vs. container-level 20/40ft). 

## M4. Alexandria QC/YC/truck cycle times (step-level)
- **Missing:** No Alexandria step times, no cycle-time distributions. Only PUB-SIM net moves/hour (QC 24-32, YC 15-21).
- **Impact:** Cannot fit real service-time distributions for Alexandria equipment.
- **Proposed handling:** **Calibrate** (not fit) mean move/cycle times for Alexandria so simulated net moves/hour fall near PUB-SIM ranges. Record calibration targets and resulting parameters. Use stochastic variation (e.g., triangular/lognormal around calibrated mean) as **ASSUMED** distribution shape, with sensitivity noted. Separately, use Taranto published triangular step parameters (PUB-PARAM) only in the Taranto verification case.
- **Need from you:** Confirm this calibration approach is acceptable for the course.

## M5. Alexandria truck travel times / distances / yard layout
- **Missing:** No distances, speeds, route map, yard coordinates.
- **Impact:** Cannot model geometry realistically.
- **Proposed handling:** Represent truck cycle as stochastic segments (QC pickup + travel loaded + YC drop + travel empty + YC pickup + travel loaded + QC drop + travel empty as applicable) with an **ASSUMED** mean travel-time parameter calibrated together with M4 to match PUB-SIM productivity. Alternatively a single aggregate truck-cycle-time distribution (ASSUMED). Expose travel-time/speed multiplier for scenario S4.
- **Need from you:** Prefer aggregate truck cycle (simpler) or segmented travel model (more explainable for "faster trucks")? I recommend segmented with assumed distance/speed so S4 is meaningful.

## M6. QC assignment to berths/ships and QCs per ship
- **Missing:** Which QCs serve which berth; how many QCs per ship.
- **Impact:** Affects service time and utilization.
- **Proposed handling (ASSUMED):** 3 berths, 5 QCs total pooled. A berthed ship gets 1-3 QCs depending on availability and its length; the delivered default cap is 3. QCs are dynamically pooled and released at ship completion; FCFS berthing. The static dedicated-pair rule is tested as S3.
- **Need from you:** Confirm max QCs per ship (1, 2, or 3?) and whether QCs are pooled or fixed to berths.

## M7. Yard block assignment / storage location policy
- **Missing:** No yard-block assignment rule, no ALX-1/ALX-2 name mapping.
- **Impact:** Block-level congestion not modelable.
- **Proposed handling:** Aggregate yard into one logical yard resource served by 8 yard cranes (RTG) with FCFS job queues; do not model individual blocks. Document as simplification (matches "yard crane" KPI level). Yard capacity (15,666 TEU, REAL) used only as a context/bound check, not as a detailed slot model.
- **Need from you:** Confirm aggregate-yard abstraction is acceptable.

## M8. Truck fleet composition / role of non-tractor equipment
- **Missing:** 25 trucks (terminal tractors) vs 15 heavy top-lift trucks vs 8 empty-handler side spreaders - roles unclear.
- **Impact:** Which equipment moves containers between quay and yard?
- **Proposed handling (ASSUMED):** Model the 25 terminal tractors as the horizontal transport resource ("trucks" in KPIs/scenarios). Top-lift/empty-handler equipment excluded from the main tandem-line flow except as a noted simplification; can be mentioned as supporting equipment. Scenario S2 varies the 25-truck fleet.
- **Need from you:** Confirm.

## M9. Truck dispatching policy
- **Missing:** Pooled vs dedicated-per-QC; dispatching rules.
- **Impact:** Affects blocking/starvation and S3/S5.
- **Proposed handling:** Baseline = pooled FCFS dispatch (ASSUMED). S3 compares static/dedicated assignment vs dynamic/nearest-available. S5 compares independent dispatching vs integrated truck-crane scheduling heuristic (to be defined).
- **Need from you:** Confirm baseline policy.

## M10. Equipment breakdowns / shifts / weather / gate/rail flows
- **Missing:** No reliability, calendar, or external-flow data.
- **Proposed handling:** Exclude. Continuous operation over simulation horizon. Document as assumption (Taranto also excludes rail/truck-gate flows).
- **Need from you:** Confirm.

## M11. Costs for recommendation (trucks/cranes/penalties)
- **Missing:** No cost data in sources.
- **Impact:** Required for "recommendation with cost or risk" and optional optimization.
- **Proposed handling (ASSUMED, must be labeled):** Use placeholder cost model with transparent parameters, e.g. `truck_hourly_cost = C_t`, `qc_hourly_cost = C_qc`, `yc_hourly_cost = C_yc`, `ship_waiting_penalty = C_wait`. I can either (a) use normalized dimensionless cost units (recommended if no real costs) or (b) use illustrative USD values you provide. **I will not invent "real" costs.**
- **Need from you:** Provide cost values/ranges, or authorize normalized-cost assumption for the recommendation.

## M12. "Faster trucks barely raise yard throughput" claim source (MTR study)
- **Missing:** The referenced MTR yard-truck study is not in provided files.
- **Proposed handling:** Treat as a hypothesis to test (S4). Do not cite as published result. Cite only the assignment brief as the origin of the hypothesis and report simulation evidence for/against.
- **Need from you:** Confirm.

## M13. PDF metadata / full venue for ALX papers
- **Missing:** Exact venue/year/DOI for the two Said/El-Horbaty Alexandria PDFs is not fully confirmed from extracted metadata (file1 metadata creation 2014-07-22; file2 2015-01-27; titles differ from data-pack short names).
- **Proposed handling:** Cite author/title as given in PDFs and mark venue/year as "to be confirmed from front matter" in report draft; do not fabricate DOI/journal.
- **Need from you:** If you know the exact citation/venue, please provide it.

## M14. Container-type mix and per-ship container breakdown in ALX-1 Table II
- **Missing in extract:** Full/hazardous/reefer/empty breakdown was not transcribed (ambiguous blank cells in PDF).
- **Proposed handling:** Not required for TEU-level KPIs. Ignore unless you want container-type modeling.
- **Need from you:** Confirm TEU-level is sufficient.

## Summary of decisions requested

Please confirm or correct: (1) service time = operation time, waiting-before-berth not validated; (2) start-to-start interarrivals used; (3) TEU-level modeling; (4) Alexandria cycle times calibrated to PUB-SIM ranges (not fitted); (5) segmented truck travel model with assumed speed/distance; (6) pooled QCs, max 3 per ship default; (7) aggregate yard (8 YCs), no block geometry; (8) 25 tractors are the modeled truck fleet; (9) baseline pooled FCFS dispatch; (10) no breakdowns/shifts/weather/gate-rail; (11) normalized/placeholder costs unless you provide values; (12) MTR claim treated as hypothesis only; (13) cite ALX papers conservatively; (14) ignore container-type mix.

## Implementation status (Phase 7 final audit)

What the delivered model actually implements, so no assumption above is over-claimed:

| Item | Status |
|---|---|
| M4 calibration | Implemented as a single non-productive gap (1.9 min/move) applied to every QC move. Not a step-level fit. |
| M5 truck travel | Implemented as fixed ASSUMED distances (500/350/400 m) with BORROWED Taranto speeds and a speed multiplier. |
| M6 QCs per ship | Implemented: pooled QCs, 1-3 per ship via a length threshold; `max_qcs` sensitivity uses 2/3/4. |
| M7 yard | Implemented: aggregate yard pools (import/export/other) served by pooled yard cranes; no block geometry. |
| M8 truck fleet | Implemented: 25 terminal tractors as the horizontal-transport resource. |
| M9 dispatching | Implemented. Baseline is pooled trucks with discharge-priority dispatch and `push` load prefetch. Alternatives: `fifo` (independent dispatch) and `pull` (QC waits for the truck; integrated tandem-line). Static crane assignment (`reserved_per_ship = 2`) is the S3 alternative to dynamic pooled assignment. |
| M10 breakdowns/shifts | Excluded, as proposed. |
| M11 costs | Used only as **normalised** ratios (truck 1, QC 3, YC 1.5); costs support break-even and conditional recommendations, not absolute prices. |

Consequence: dedicated vs pooled crane assignment and integrated vs independent dispatching are implemented and measured, but the conclusions remain conditional on the calibrated gap and normalised costs; they are not cost-optimal decisions for the real terminal.
