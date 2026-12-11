# DATA PACK: Container Terminal Simulation (Group 2)

Extracted from three attached papers. Every value carries a source tag and a status tag.
**Do not invent values that are not in this file. If you need something that is missing, list it and ask.**

## 0. Sources and tags

| Tag | Paper |
|---|---|
| **[TAR]** | Maione, G. (2008). *Discrete-Event Simulation of a Complex Intermodal Container Terminal.* ICINCO 2008, pp. 171-176. DOI 10.5220/0001499801710176. (Taranto Container Terminal, data from year 2004; Arena model) |
| **[ALX-1]** | Said, G.A.E.-N.A. & El-Horbaty, E.-S.M. *A Simulation Modeling Approach for Optimization of Storage Space Allocation in Container Terminal.* (Alexandria; Flexsim; real log data for 3-11 March 2014) |
| **[ALX-2]** | Said, G.A.E.-N.A., Mahmoud, A.M., El-Horbaty, E.-S.M. *Solving Container Terminals Problems Using Computer-Based Modeling.* (Alexandria; Flexsim; one simulated week) |

| Status | Meaning |
|---|---|
| **REAL** | Reported by the paper as observed/real data |
| **PUB-SIM** | Output of the paper authors' own simulation (NOT real observations) |
| **PUB-PARAM** | Published modeling parameter or assumption (not a measurement we can refit) |
| **DERIVED** | Computed by us from the values above (calculation shown) |
| **MISSING** | Needed but not in any source (see section 8) |

Units: Taranto durations are in **minutes**, distances in **metres**, speeds in **m/min** [TAR §4.2]. TEU = twenty-foot equivalent unit.

---

## 1. Read this first: five things that change how the data may be used

1. **Validation target = REAL data only.** The only real operational data for Alexandria is the 12-ship table in section 4 (and the annual throughput of 500,000 TEU). The queue/utilization/throughput tables in [ALX-2] (my section 5) are the authors' *simulation output*, so use them only as a secondary reference, not as ground truth.
2. **The "model" times in [ALX-1] Table II are not a validation of anything.** The authors' Flexsim model reports ship times about 44% *shorter* than the real ones. They call this an "optimization" result. Our baseline should try to **reproduce the actual times** (`actual_op_minutes_reported`), and treat `paper_model_minutes` only as a comparison column.
3. **The paper's "54% reduction" does not match its own numbers.** From the paper's totals, (11353 - 6403) / 11353 = **43.6%**. Do not quote 54%.
4. **The "faster trucks barely raise yard throughput" claim is NOT in any of these three papers.** It comes from the MTR yard-truck study named in the assignment, which we do not have. Treat it as a **hypothesis to test**, not a result to cite. For context, [TAR] says trailer count/speed was sufficient for *unloading* but loading was limited by trailers (TR3 and TR4 about 94-99% busy), so the answer may depend on the process side.
5. **Distribution fitting is only possible in a limited way.** Alexandria gives only 12 ships (11 interarrival values); Taranto gives *published triangular parameters*, not raw samples. See section 8 for how to handle this honestly. Label every distribution as FITTED (to the 12 ships), PUB-PARAM (published), or ASSUMED.

---

## 2. Alexandria Container Terminal: equipment and layout

| Parameter | Value | Unit | Source | Status |
|---|---|---|---|---|
| Quay length | 530 | m | ALX-1 §III.A; ALX-2 p.6 | REAL |
| Water depth | 14 | m | ALX-1; ALX-2 | REAL |
| Terminal area | 163,000 | m² | ALX-1; ALX-2 | REAL |
| Quay cranes (QC) | 5 | units | ALX-1; ALX-2 | REAL |
| Yard cranes (RTG gantry cranes) | 8 | units | ALX-1; ALX-2 | REAL |
| Trucks (terminal tractors) | 25 | units | ALX-1; ALX-2 | REAL |
| Heavy top-lift trucks | 15 | units | ALX-1; ALX-2 | REAL |
| Empty-handler side spreaders | 8 | units | ALX-1; ALX-2 | REAL |
| Annual throughput (current) | 500,000 | TEU/year | ALX-2 p.5, p.9 | REAL |
| Berths (from berth-planner figure) | 3 berths at 0-125 m, 125-300 m, 300-525 m | m | ALX-2 Fig. 5 | PUB-PARAM (read visually from a figure) |
| Berth allocation rule | First Come First Serve | n/a | ALX-1 §IV.A | PUB-PARAM |
| Equipment assumption | All resources of the same type have identical specifications | n/a | ALX-1 §IV.A | PUB-PARAM |
| Container sizes | 20 ft and 40 ft (1 and 2 TEU) | n/a | ALX-1; ALX-2 | REAL |
| Container types | full, hazardous, reefer, empty | n/a | ALX-1 | REAL |

Note: the papers do not state which QC is assigned to which berth, nor the yard truck routes or distances.

### Yard storage capacity [ALX-1 Table I], REAL

| Yard type | Yard name | Capacity (TEU) |
|---|---|---|
| Export | Export | 1050 |
| Export | Export A | 600 |
| Export | Export B | 930 |
| Import | Import B | 930 |
| Import | C | 1860 |
| Import | D | 1920 |
| Import | H | 1950 |
| Import | F | 1536 |
| Import | Yard 65 | 448 |
| Import | Yard 32 | 336 |
| Hazardous | Hazardous | 486 |
| Reefers | Reefers | 500 |
| Empty | Empty | 540 |
| Empty | Yard 22 | 2400 |
| Empty | Yard 60 | 180 |

Subtotals (checked by us): Export 2580, Import 8980, Hazardous 486, Reefers 500, Empty 3120, **Total 15,666 TEU**.
Caution: [ALX-2] Fig. 2 and Table 3-4 label the yards differently (B1, B2, C1, C2, D1, D2, E1, E2). The two papers do not give a mapping, so do not merge the names.

---

## 3. Alexandria: real ship-visit data (3-11 March 2014) [ALX-1 Table II]

File: **`alexandria_ships_2014.csv`** (attached separately). 12 ship visits, 9,531 TEU total, REAL.

Columns: ship id, operation start, operation end, ship length (m), discharge 20ft/40ft/TEU, load 20ft/40ft/TEU, total TEU, reported actual operation minutes, minutes recomputed from timestamps, the paper's model minutes, interarrival time from previous ship's start.

Checks we performed:
- For every ship, `20ft + 2 x 40ft = TEU` holds for both discharge and load.
- Totals reproduce the paper: **9,531 TEU, 11,353 actual minutes, 6,403 model minutes**.
- The reported actual minutes equal the end minus start timestamps for all 12 ships.
- **Ship 1 end time** is printed as "08:00 M" in the paper. We set it to **20:00** because 960 min = 16 h after 04:00. This is an inference, so flag it.
- The paper's totals row prints 2239 (20ft) and 3696 (40ft) containers, but the rows we read sum to 2219 and 3656, and only our sums satisfy 20ft + 2 x 40ft = 9,531. Use the TEU columns; ignore the paper's totals row for container counts.
- The paper's per-type breakdown (full / hazardous / reefer / empty) is in the original PDF (ALX-1 Table II, p.4). It was not transcribed because the table's blank cells make the column positions ambiguous. Attach the PDF if the agent needs it.

Summary statistics (DERIVED, n = 12 ships, 11 interarrivals):

| Statistic | Value |
|---|---|
| Mean interarrival (start to start) | 846.8 min (about 14.1 h) |
| Std. dev. of interarrival | 450.1 min (CV about 0.53) |
| Min / max interarrival | 225 / 1455 min |
| Mean TEU per ship | 794.3 |
| Mean actual operation time per ship | 946.1 min (about 15.8 h) |
| Longest / shortest operation | 2625 min (ship 12) / 150 min (ship 10) |
| Ships overlapping in time | Several (e.g. ships 5 and 6; 7 and 8; 11 and 12), consistent with 3 berths |

The CV below 1 means arrivals are more regular than Poisson. With 11 samples this is only indicative.
Also note: the timestamps are *operation start/end*, not arrival/berthing/departure, so ship waiting time before berthing is NOT in the data.

---

## 4. Alexandria: yard and quay productivity from the paper authors' simulation [ALX-2], PUB-SIM

Use as a secondary reference only (see section 1, point 1).

**Quay cranes [ALX-2 Table 2]**

| Crane | Working % | Net moves/hour | Throughput (moves) |
|---|---|---|---|
| 1 | 40.3 | 24.8 | 2771 |
| 2 | 38.7 | 25.5 | 2735 |
| 3 | 39.0 | 24.4 | 2644 |
| 4 | 41.1 | 24.8 | 2827 |
| 5 | 38.4 | 32.3 | 3444 |
| Total | | | 14,421 |

Crane 5 is reported as assigned to long container ships and as waiting least for trucks.

**Quay crane waiting for trucks [ALX-2 Fig. 6]**: bar chart, units not stated. Approximate visual readings only: crane 1 about 8.7, crane 2 about 7.8, crane 3 about 9.3, crane 4 about 9.0, crane 5 about 0.5. Do not use these as precise values.

**Yard cranes [ALX-2 Table 3]**

| Yard crane | Working % | Net moves/hour |
|---|---|---|
| Gantry, Export, Yard B1 | 21.0 | 14.5 |
| Gantry, Export, Yard B2 | 18.9 | 16.0 |
| Gantry, Import, Yard C1 | 30.5 | 21.0 |
| Gantry, Import, Yard C2 | 32.2 | 19.1 |
| Gantry, Import, Yard D1 | 28.5 | 21.1 |
| Gantry, Import, Yard D2 | 33.4 | 18.5 |
| Gantry, Import, Yard E1 | 29.5 | 21.3 |
| Gantry, Import, Yard E2 | 34.7 | 18.4 |
| Heavy top-lift / empty handler (Empty, Export A, Reefers, Hazardous) | 21.0 | 15.5 |

**Yard block transactions, average [ALX-2 Table 4]**: Import 2046; Export 1040; Empty 1548; Reefer 543; Hazardous 369.
**Terminal tractor throughput [ALX-2 Table 5]**: 14,421.
**Authors' claim**: throughput rises from 500,000 to 730,000 TEU/year; berth planner shows 14,000 TEU/week (14,000 x 52 = 728,000). This is a capacity-style model result, not an observation. Note the real observed week was 9,531 TEU, which matches 500,000 / 52 = 9,615 TEU/week (DERIVED).

---

## 5. Taranto Container Terminal: process model and parameters [TAR]

### 5.1 Layout, resources and rules (PUB-PARAM unless stated)

- Scope: **1 vessel berthed**; unloads full TEUs, loads full and empty TEUs; **1300 TEU** handled: **508 unloaded (39%)**, **792 loaded (61%)**. Based on average ship size because actual ship size was not available.
- Simulation ends when unloading and loading finish (terminating simulation). Rail and truck-gate transfers are excluded.
- **4 quay cranes**: QC1, QC2 unload; QC3, QC4 load (separate ship sections, so unload and load run in parallel).
- **5 trailers per QC**: TR1-TR4 sets assigned to QC1-QC4 respectively (20 trailers total).
- Trailer carries always **2 TEU**; speed **300 m/min loaded, 400 m/min empty**. **Closest trailer** is selected for a task.
- Yard crane assignment: YC1 serves transshipped TEUs (unloading); YC2/YC3 serve exported TEUs; for loading, YC4 serves empty TEUs and YC5 serves full TEUs (loaded by QC3); YC6 and YC7 serve full TEUs (loaded by QC4); **YC7 has priority over YC6** (closer to quay). Priority is also given to empty over full TEUs.
- Each yard crane works one block for unloading from ships; two yard cranes per block for loading.

### 5.2 Operation cycles, minutes, 2 TEU per cycle [TAR Tables 6-7]

**Quay crane** (8 steps): S1, S3, S5, S7 = Triangular(0.4375, 0.5, 0.75); S2 = S6 = 0.333; S4 = S8 = 0.667.
**Yard crane** (8 steps): S1, S3, S5, S7 = Triangular(0.125, 0.375, 0.625); S2 = S6 = 0.25; S4 = S8 = 0.5.
Step meaning: pick TEU 1, move loaded, release TEU 1, move back empty, pick TEU 2, move loaded, release TEU 2, move back empty. Return moves are twice as long because the crane is "more unstable without TEUs" [TAR].
The triangular form is used because the authors only had min / most-likely / max estimates, so these are **not fitted distributions**.

DERIVED:
- QC mean cycle = 4 x 0.5625 + 2 x 0.333 + 2 x 0.667 = 4.25 min per 2 TEU, i.e. 2.125 min/TEU, about **28.2 moves/h**. (The paper uses ct = 30 moves/h as "most likely"; Fig. 1 uses 42.)
- YC mean cycle = 4 x 0.375 + 2 x 0.25 + 2 x 0.5 = 3.0 min per 2 TEU, i.e. 1.5 min/TEU, **40 moves/h**.

### 5.3 Annual cargo flows, 2004 [TAR Tables 1-5], REAL (year 2004 observations)

- Loaded TEUs 381,396 (full 273,224 + empty 108,172). Unloaded TEUs 381,922 (full 285,488 + empty 96,434). Total 763,318. Rail 44,486 (5.8%), road 64,648 (8.5%).
- Traffic: 346 vessel ships and 570 feeder ships in 2004 (assumption based on 2003 data plus 15.9% growth).
- Avg TEUs per call: vessels unload [164, 825], load [441, 1102], total about 1266; feeders unload [169, 570], load [0, 401], total about 570 (ranges because the vessel/feeder split x, y was not observable; assumed x = y = 114,329).
- Vessel ship flows (Table 4): unload to feeder 114,329 (66.80%), to train 24,356 (14.23%), to truck 32,474 (18.97%), total 171,159. Load from feeder 114,329 (42.81%), from empty blocks 108,172 (40.50%), from train 19,100 (7.15%), from truck 25,466 (9.54%), total 267,067. Rail-to-road ratio 6:8.
- Feeder ship flows (Table 5): unload to vessel 114,329 (54.24%), to empty blocks 96,434 (45.76%), total 210,763; load from vessel 114,329.
- For vessel ships, unloaded/loaded = 39%/61%; for feeders 65%/35%.

### 5.4 Reference formula [TAR eq. 8-9]

STT_min = nc / (ct x nqc). Example: ct = 30 moves/h, 508 unloaded with 2 cranes and 792 loaded with 2 cranes: STT_min = max{8.5, 13.2} = **13.2 h**.

---

## 6. Taranto: authors' simulation results, PUB-SIM (reference only)

10 replications, different seeds, terminating runs (each ends after 1300 TEUs).

- **Ship turnaround time (STT)**: min 891, max 902, mean **898 min** (about 15 h). With TEUs split equally across the 4 QCs: 714 / 723 / mean **718 min** (about 12 h).
- The authors "validate" by noting only that results are above the 13.2 h theoretical lower bound and below the real terminal's one-ship-per-day rate. That is weak validation, so don't copy that approach.

**Utilization [TAR Table 10]** (average; min and max of run averages):
QC1 0.6104 (0.6019-0.6218); QC2 0.6122 (0.6036-0.6265); QC3 0.9919 (0.9913-0.9926); QC4 0.9378 (0.9324-0.9439); TR1 0.4818 (0.4614-0.5013); TR2 0.4828 (0.4660-0.5049); TR3 0.9897 (0.9890-0.9899); TR4 0.9360 (0.9307-0.9425); YC1 0.5712 (0.5302-0.5970); YC2 0.1150 (0.0892-0.1692); YC3 0.1617 (0.1055-0.1812); YC4 0.8642 (0.8612-0.8724); YC5 0.9825 (0.9818-0.9831).

**Waiting time in queue [TAR Table 8]** (minutes, as implied by the text; average / max of run averages / max value):
TR1 0.0788 / 0.1393 / 5.0002; TR2 0.0807 / 0.1613 / 4.7440; YC1 3.5193 / 4.6946 / 17.7338; YC2 0.0612 / 0.1264 / 1.9246; YC3 0.0989 / 0.1965 / 2.0696; TR3 1.0662 / 1.1135 / 6.8421; TR3* 28.4835 / 28.6313 / 770.44; TR4 5.1725 / 5.2450 / 418.21; TR4* 1.2628 / 1.3079 / 7.8171; QC3 7.2326 / 7.3267 / 10.5871; QC4 5.9521 / 6.0713 / 10.2105.
(TR3*/TR4* = trailer waiting for the full-TEU yard crane YC5/YC7.)

**Number in queue [TAR Table 9]** (average): TR1 0.0111; TR2 0.0114; YC1 0.6708 (max 6); YC2 0.0026; YC3 0.0056; TR3 0.2018; TR3* 0.8882; TR4 0.5703; TR4* 0.1392; QC3 1.5947 (max 3); QC4 1.3124 (max 3).

**Authors' conclusions**: unloading side does not need more trailers or yard cranes; the loading side (TR3, TR4) is almost always busy and would benefit from at least one more trailer; priorities (empty over full, YC7 over YC6) cause the very long TR3*/TR4 waits.

---

## 7. Mapping to the project's KPIs and validation plan

| KPI | Real data available? | Where |
|---|---|---|
| Ship service time (operation duration) | YES, 12 ships | Section 3 |
| Container throughput per week | YES, 9,531 TEU in the week (about 500k/yr) | Sections 2-3 |
| Berth occupancy | Computable from the 12 ship start/end times and the 3 berth (or 530 m quay) layout | Section 3 |
| Ship waiting time before berth | NO (not in data) | Missing |
| QC utilization / moves per hour | Only as PUB-SIM (Alexandria 38-41% working, 24-32 moves/h) | Section 4 |
| YC utilization | Only as PUB-SIM (19-35% working) | Section 4 |
| Truck utilization, crane waiting for trucks | Only PUB-SIM (Taranto, section 6; Alexandria Fig. 6 approximate) | Sections 4, 6 |

Suggested validation design: Alexandria baseline (5 QC, 8 yard cranes, 25 trucks) driven by the 12 ships; compare simulated per-ship operation time and weekly throughput against the real values. Taranto data can be used as a **second, independent verification case** (single ship, 4 QC, 5 trailers per QC) with the authors' STT of about 898 min as a cross-check, not as proof.

---

## 8. Missing parameters (the agent must list these and ask, not invent)

1. Real arrival time distribution (only 11 interarrival values; no arrival-before-berthing times, no waiting times).
2. Ship size distribution beyond 12 values; per-type container mix is in the PDF only.
3. Alexandria cycle times for QC, YC, trucks (only "net moves per hour" from PUB-SIM; no step times, no distribution).
4. Alexandria truck speeds, travel distances, yard layout coordinates, quay-to-block distances.
5. Which QCs serve which berth; how many QCs per ship; yard block assignment rules.
6. Truck allocation per QC or pooled; the 25 trucks vs. top-lift trucks and side spreaders roles.
7. Equipment breakdowns, shift patterns, weather.
8. Costs for trucks and cranes (needed for the recommendation); must be stated as ASSUMED with a clear label.
9. The MTR yard-truck study (source of the "faster trucks" claim).

**How to handle the distribution-fitting requirement honestly (propose this to the instructor if needed):**
- *Ship interarrival and ship size*: fit candidates to the 12 real ships, run goodness-of-fit tests, and state clearly that n = 11-12 gives very low test power. Consider Erlang/gamma (CV about 0.53 suggests shape of about 3.5), compare with exponential, and justify.
- *Crane cycle times*: use the Taranto published triangular parameters (PUB-PARAM) and say so, per the assignment's data rule ("use the published parameters from the paper"). Any "fit" to samples generated from those same triangular parameters would be circular and must not be presented as fitting to real data.
- *Alexandria cycle times*: calibrate a mean service time per move so that simulated net moves per hour approximate 24-32 for QC and 15-21 for yard cranes (PUB-SIM targets); record this as calibration, not fitting.

## 9. Citation list (cite with licence/copyright note: papers are copyrighted; extracted numerical facts are cited, not reproduced)

- Maione, G. (2008). Discrete-Event Simulation of a Complex Intermodal Container Terminal. Proc. 5th Int. Conf. on Informatics in Control, Automation and Robotics (ICINCO), pp. 171-176. SciTePress. DOI 10.5220/0001499801710176.
- Said, G.A.E.-N.A. & El-Horbaty, E.-S.M. A Simulation Modeling Approach for Optimization of Storage Space Allocation in Container Terminal. (Ain Shams University). Add year/venue/arXiv ID from the PDF's source page.
- Said, G.A.E.-N.A., Mahmoud, A.M. & El-Horbaty, E.-S.M. Solving Container Terminals Problems Using Computer-Based Modeling. (Ain Shams University). Add year/venue/arXiv ID from the PDF's source page.
- Alexandria Container Terminal: www.alexcont.com (cited by the papers; accessed 2014).
