# Data sources (Phase 1)

Project: Container Terminal Simulation (Group 2)  
Primary source: `data/raw/container_terminal_data_pack.md` (consolidated extraction; read in full, with Sections 1 and 8 used as the governing rules).  
Raw PDFs inspected: `data/raw/file1_said_solving_container_terminals.pdf`, `data/raw/file2_said_storage_space_allocation.pdf`, `data/raw/file3_maione_2008_taranto.pdf` (text extracted via `pypdf` for spot-check; numerical facts below are taken from the data pack's cited extraction, not re-transcribed from rendered figures).

## Status tags (used everywhere)

- **REAL** - observed/measured/reported real-world data.
- **PUB-SIM** - published simulation output from a paper (not ground truth).
- **PUB-PARAM** - published parameter/assumption/rule from a paper (may be estimated by authors).
- **DERIVED** - computed by us from REAL/PUB values (calculation shown).
- **ASSUMED** - assumed by us because source is missing; must be confirmed.
- **MISSING** - not found in provided sources; must not be invented.

## 1) Alexandria Container Terminal (main case)

| Parameter | Value | Unit | Source (paper / location) | Status | Notes |
|---|---:|---|---|---|---|
| Terminal name/location | Alexandria Container Terminal (ACT), Alexandria port, Egypt | n/a | ALX-1 §III.A; ALX-2 p.5-6; www.alexcont.com cited by papers | REAL | Context. |
| Quay length | 530 | m | ALX-1 §III.A; ALX-2 p.6 (data pack §2) | REAL | - |
| Water depth | 14 | m | ALX-1; ALX-2 (data pack §2) | REAL | - |
| Terminal area | 163,000 | m^2 | ALX-1; ALX-2 (data pack §2) | REAL | - |
| Quay cranes (QC) | 5 | units | ALX-1; ALX-2 (data pack §2) | REAL | Type not specified beyond "quay cranes". |
| Yard cranes (RTG gantry cranes) | 8 | units | ALX-1; ALX-2 (data pack §2) | REAL | - |
| Trucks (terminal tractors) | 25 | units | ALX-1; ALX-2 (data pack §2) | REAL | Role vs. top-lift trucks unclear (see MISSING). |
| Heavy top-lift trucks | 15 | units | ALX-1; ALX-2 (data pack §2) | REAL | - |
| Empty-handler side spreaders | 8 | units | ALX-1; ALX-2 (data pack §2) | REAL | - |
| Annual throughput (current) | 500,000 | TEU/year | ALX-2 p.5, p.9 (data pack §2) | REAL | Consistent with 9,531 TEU/week observed (DERIVED). |
| Berths | 3 berths at 0-125 m, 125-300 m, 300-525 m | m ranges | ALX-2 Fig. 5 (data pack §2) | PUB-PARAM | Visually read from figure; not a precise surveyed value. |
| Berth allocation rule | FCFS (First Come First Serve) | n/a | ALX-1 §IV.A (data pack §2) | PUB-PARAM | - |
| Equipment homogeneity assumption | All resources of same type have identical specifications | n/a | ALX-1 §IV.A (data pack §2) | PUB-PARAM | Modeling assumption by paper authors. |
| Container sizes | 20 ft and 40 ft (1 and 2 TEU) | n/a | ALX-1; ALX-2 (data pack §2) | REAL | - |
| Container types | full, hazardous, reefer, empty | n/a | ALX-1 (data pack §2) | REAL | Per-type breakdown not transcribed (ambiguous in PDF). |
| Yard total capacity | 15,666 | TEU | ALX-1 Table I (data pack §2) | REAL | Sum checked (see below). |
| Yard capacity by block | Export 1050; Export A 600; Export B 930; Import B 930; C 1860; D 1920; H 1950; F 1536; Yard 65 448; Yard 32 336; Hazardous 486; Reefers 500; Empty 540; Yard 22 2400; Yard 60 180 | TEU | ALX-1 Table I (data pack §2) | REAL | Subtotals: Export 2580, Import 8980, Hazardous 486, Reefers 500, Empty 3120, Total 15666. |
| Yard block name mapping ALX-1 vs ALX-2 | No mapping given | n/a | ALX-2 Fig.2/Table 3-4 vs ALX-1 Table I (data pack §2 note) | MISSING | Do not merge names. |

## 2) Alexandria real ship-visit data (validation targets - REAL only)

Source: ALX-1 Table II, 3-11 March 2014; file `data/raw/alexandria_ships_2014.csv`.

| Parameter | Value | Unit | Source | Status | Notes |
|---|---:|---|---|---|---|
| Observation window | 2014-03-03 04:00 to 2014-03-11 11:00 | datetime | CSV timestamps | REAL | Span 11,940 min = 8.2917 days (DERIVED). |
| Number of ship visits | 12 | ships | ALX-1 Table II / CSV | REAL | - |
| Per-ship arrival/start time | see CSV `op_start` | datetime | ALX-1 Table II | REAL | Operation start, not arrival-before-berthing. |
| Per-ship operation end time | see CSV `op_end` | datetime | ALX-1 Table II | REAL | Ship 1 end printed "08:00 M" in paper; set to 20:00 (960 min). **Inferred** (flagged). |
| Per-ship length | 98-223 | m | ALX-1 Table II | REAL | - |
| Per-ship discharge/load (20ft,40ft,TEU) | see CSV | containers/TEU | ALX-1 Table II | REAL | TEU identity holds for every ship. |
| Total TEU (week) | 9,531 | TEU | ALX-1 Table II total / CSV | REAL | Primary throughput validation target. |
| Total actual operation minutes | 11,353 | min | ALX-1 Table II total / CSV | REAL | Sum of per-ship operation durations. |
| Per-ship actual operation minutes | 150-2625 | min | ALX-1 Table II / CSV | REAL | Matches timestamps for all 12 ships. |
| Paper "model" minutes (per ship / total) | 95-2191 / 6,403 | min | ALX-1 Table II | PUB-SIM | Authors' simulation output; NOT a validation target for our baseline. |
| "54% reduction" claim | paper states 54%; computed = 43.6% | % | ALX-1 text vs. totals | PUB-SIM (misreported) | Do not quote 54%; use 43.6% only when describing paper's own numbers. |
| Interarrival times (start-to-start) | 1260,1230,1005,1215,225,1455,315,1125,630,555,300 | min | Derived from CSV timestamps | DERIVED | n=11; mean 846.8, std 450.1, CV 0.53, min 225, max 1455. |
| Weekly throughput consistency | 500,000/52 = 9,615 | TEU/week | ALX-2 annual throughput | DERIVED | 0.9% diff vs 9,531 observed. |
| Berth occupancy proxy (3 berths, 7-day window) | 0.3754 | fraction | Derived from CSV | DERIVED | 11,353/(3*7*24*60). Denominator choice must be stated; not a direct observation. |
| Berth occupancy proxy (3 berths, observed span) | 0.3169 | fraction | Derived from CSV | DERIVED | 11,353/(3*11,940). |
| Ship waiting time before berthing | - | min | - | MISSING | Timestamps are operation start/end only. |
| Per-type container mix (full/hazardous/reefer/empty) | in PDF but not transcribed | - | ALX-1 Table II p.4 | MISSING (in provided extract) | PDF has ambiguous blank cells; needs careful manual extraction if required. |

## 3) Alexandria PUB-SIM reference values (secondary only, not validation targets)

Source: ALX-2 (Said, Mahmoud & El-Horbaty). "Solving Container Terminals Problems..." Tables 2-5, Fig. 6.

| Parameter | Value | Unit | Source | Status | Notes |
|---|---:|---|---|---|---|
| QC working % | QC1 40.3, QC2 38.7, QC3 39.0, QC4 41.1, QC5 38.4 | % | ALX-2 Table 2 | PUB-SIM | Secondary reference. |
| QC net moves/hour | QC1 24.8, QC2 25.5, QC3 24.4, QC4 24.8, QC5 32.3 | moves/h | ALX-2 Table 2 | PUB-SIM | Used as calibration target range (24-32) for Alexandria, labeled CALIBRATION. |
| QC throughput (moves) | 2771,2735,2644,2827,3444; total 14,421 | moves | ALX-2 Table 2 | PUB-SIM | - |
| QC waiting for trucks | QC1~8.7, QC2~7.8, QC3~9.3, QC4~9.0, QC5~0.5 | unknown (chart units) | ALX-2 Fig. 6 | PUB-SIM | Approximate visual reading only; do not use as precise values. |
| YC working % | 21.0,18.9,30.5,32.2,28.5,33.4,29.5,34.7,21.0 | % | ALX-2 Table 3 | PUB-SIM | - |
| YC net moves/hour | 14.5,16.0,21.0,19.1,21.1,18.5,21.3,18.4,15.5 | moves/h | ALX-2 Table 3 | PUB-SIM | Calibration target range 15-21 for Alexandria. |
| Yard block transactions avg | Import 2046, Export 1040, Empty 1548, Reefer 543, Hazardous 369 | transactions | ALX-2 Table 4 | PUB-SIM | - |
| Terminal tractor throughput | 14,421 | moves | ALX-2 Table 5 | PUB-SIM | - |
| Claimed improved throughput | 730,000 (from 500,000) | TEU/year | ALX-2 p.9 / Fig.5 | PUB-SIM | Capacity-style model result, not observed. |

## 4) Taranto Container Terminal (verification case)

Source: Maione, G. (2008), ICINCO, DOI 10.5220/0001499801710176. Data pack §5-6.

| Parameter | Value | Unit | Source | Status | Notes |
|---|---:|---|---|---|---|
| Scope | 1 vessel berthed, terminating simulation | n/a | TAR §1-2 | PUB-PARAM | Not a steady-state multi-ship model. |
| TEUs handled | 1,300 total; 508 unloaded (39%), 792 loaded (61%) | TEU | TAR §2 (data pack §5.1) | PUB-PARAM | Based on average ship size; not observed single-ship record. |
| Quay cranes | 4 (QC1-QC2 unload, QC3-QC4 load) | units | TAR §2/Table context | PUB-PARAM | Split by function. |
| Trailers per QC | 5 | units/QC | TAR §2 | PUB-PARAM | 20 total. |
| Trailer capacity | 2 | TEU | TAR §2 | PUB-PARAM | Always 2 TEU. |
| Trailer speed loaded / empty | 300 / 400 | m/min | TAR §2 | PUB-PARAM | - |
| Trailer selection rule | Closest trailer | n/a | TAR §2 | PUB-PARAM | - |
| Yard cranes | 7 (YC1-YC7) with specified assignments | units | TAR §2 (data pack §5.1) | PUB-PARAM | YC7 priority over YC6; empty over full priority. |
| QC cycle steps (2 TEU/cycle) | S1,S3,S5,S7=Triangular(0.4375,0.5,0.75); S2=S6=0.333; S4=S8=0.667 | min | TAR Tables 6-7 (data pack §5.2) | PUB-PARAM | Published parameters, not fitted to raw samples. |
| YC cycle steps (2 TEU/cycle) | S1,S3,S5,S7=Triangular(0.125,0.375,0.625); S2=S6=0.25; S4=S8=0.5 | min | TAR Tables 6-7 (data pack §5.2) | PUB-PARAM | - |
| QC mean cycle (derived) | 4.25 min / 2 TEU = 2.125 min/TEU = 28.2 moves/h | min, moves/h | Data pack §5.2 DERIVED | DERIVED | Paper also cites 30 moves/h "most likely". |
| YC mean cycle (derived) | 3.0 min / 2 TEU = 1.5 min/TEU = 40 moves/h | min, moves/h | Data pack §5.2 DERIVED | DERIVED | - |
| Annual cargo flows (2004) | Loaded 381,396; Unloaded 381,922; Total 763,318 | TEU/year | TAR Tables 1-5 (data pack §5.3) | REAL (2004 observation) | Context only; not used for Alexandria validation. |
| Vessel/feeder calls (2004) | 346 vessel ships, 570 feeder ships | calls/year | TAR Table 1-2 | REAL (2004) / assumption noted | Assumption based on 2003 + 15.9% growth (paper). |
| STT lower bound formula | STT_min = nc/(ct*nqc); example 13.2 h | h | TAR eq. 8-9 | PUB-PARAM | Theoretical lower bound. |
| Published STT (10 reps) | min 891, max 902, mean 898 | min | TAR §6 (data pack §6) | PUB-SIM | Cross-check reference only. |
| Published STT equal split | min 714, max 723, mean 718 | min | TAR §6 | PUB-SIM | Sensitivity case in paper. |
| Published utilizations/waits/queue lengths | see data pack §6 | various | TAR Tables 8-10 | PUB-SIM | Cross-check reference only; not ground truth. |

## 5) Values explicitly NOT available / NOT to be invented

| Parameter | Status | Proposed handling (for confirmation) |
|---|---|---|
| Alexandria ship arrival-before-berthing times / waiting times | MISSING | Do not model pre-berth waiting from data; report "waiting before berthing not in real data" and treat service time as operation time (berth start to end). If queueing is modeled, arrivals are generated/assumed and labeled. |
| Alexandria QC/YC/truck step-time distributions | MISSING | Use Taranto triangular step times only as PUB-PARAM for a Taranto-style mechanism check; for Alexandria calibrate mean service time per move to match PUB-SIM net moves/h ranges (QC 24-32, YC 15-21). Record as CALIBRATION. |
| Alexandria truck travel distances/speeds/yard layout coordinates | MISSING | Model truck travel as a calibrated stochastic cycle time (or distance/speed proxy) with explicit ASSUMED parameters; sensitivity-test speed. |
| QC-to-berth assignment; QCs per ship | MISSING | Propose simple rule: pooled QCs assigned to berthed ships up to a max-per-ship (ASSUMED, to confirm); FCFS berthing. |
| Yard block assignment / storage policy | MISSING | Abstract yard as aggregate YC-served resource (no block-level geography) unless needed; document simplification. |
| Truck dispatching policy (pooled vs per-QC) | MISSING | Baseline: pooled dispatch (ASSUMED). Scenario S3/S5 will test alternatives. |
| Equipment breakdowns, shifts, weather | MISSING | Exclude; document as simplifying assumption. |
| Costs (truck, crane, hourly operating/penalty) | MISSING | Use ASSUMED costs with clearly labeled table; ask you for values before Phase 8 recommendation. |
| MTR yard-truck study (source of "faster trucks" claim) | MISSING | Treat as hypothesis to test; do not cite as published result. |
| Per-type container mix (full/hazardous/reefer/empty) for the 12 ships | MISSING in extract | Not needed for TEU-level KPIs; ignore unless scope changes. |

## 6) Source citation details (for report)

| ID | Citation | Licence/copyright note |
|---|---|---|
| ALX-1 / ALX-2 (data pack IDs) | Said, G.A.E.-N.A. & El-Horbaty, E.-S.M. "A Simulation Modeling Approach for Optimization of Storage Space Allocation in Container Terminal." Ain Shams University. (Local PDF metadata: 2015; full venue/DOI to confirm from PDF front matter.) | Copyrighted academic paper; local copy for coursework; cite extracted facts only. |
| ALX-2 (data pack) | Said, G.A.E.-N.A., Mahmoud, A.M. & El-Horbaty, E.-S.M. "Solving Container Terminals Problems Using Computer-Based Modeling." Ain Shams University. (Local PDF metadata: 2014.) | Copyrighted academic paper; local copy for coursework; cite extracted facts only. |
| TAR | Maione, G. (2008). "Discrete-Event Simulation of a Complex Intermodal Container Terminal..." Proc. 5th Int. Conf. on Informatics in Control, Automation and Robotics (ICINCO), pp. 171-176. SciTePress. DOI 10.5220/0001499801710176. | © SciTePress/INSTICC. Copyrighted; cite extracted facts/parameters only. |
| ACT web | Alexandria Container Terminal: www.alexcont.com (as cited by papers; accessed 2014). | External website cited by papers; not directly scraped. |
| Data pack | Project-provided `container_terminal_data_pack.md` (consolidation of extracted facts from above sources). | Internal project artifact; cites original sources. |
