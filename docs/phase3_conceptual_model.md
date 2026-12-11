# Phase 3 - Conceptual model

## 1. Purpose and decision supported

The model represents quay-to-yard container handling at Alexandria Container Terminal (ACT) to support a decision about **how many trucks and cranes** to deploy and to test the hypothesis: *"faster trucks barely raise yard throughput; integrated truck-crane scheduling matters."* The hypothesis is treated as a testable claim (not a published result; D-014).

## 2. System boundary

**Included (modeled):**
- Ship arrival to berth (FCFS, 3 berths).
- Berth allocation and QC assignment (pooled QCs, max QCs/ship parameter, default 3; limited by ship length/berth/availability).
- Quay crane handling: discharge (ship -> quay/truck pickup point) and load (truck/quay pickup point -> ship) as container moves.
- Horizontal transport by terminal tractors (25 baseline) between quay and yard pools.
- Yard crane handling in three pools (import/export/other) representing Alexandria Table 3 configuration (PUB-PARAM abstraction).
- Reverse flow: yard retrieval -> truck -> QC load onto ship.
- Blocking/starvation caused by finite trucks, finite QCs, and finite yard cranes.

**Excluded (documented simplifications):**
- Gate/truck-in/truck-out flows and rail transfers (also excluded in Taranto; no Alexandria data).
- Vessel stowage planning, container rehandles/reshuffles inside blocks, detailed yard slot coordinates.
- Equipment breakdowns, maintenance, shift changes, weather, labor.
- Pre-berth anchorage waiting as a validated real process (no real data). Simulated waiting is a model output only (D-008).
- Detailed customs/inspection/hazardous handling beyond the "other" pool abstraction.
- Cost realism (normalized cost units only; D-013).

## 3. Entities

| Entity | Description | Key attributes |
|---|---|---|
| Ship | A vessel call requesting discharge/load work | ship_id, arrival_time, start_service_time, finish_time, length_m, total_teu, discharge_teu, load_teu, discharge_containers, load_containers, 20ft/40ft mix, assigned_berth, assigned_qcs |
| ContainerJob | One container move (atomic handling unit for crane moves) | job_id, ship_id, direction (IMPORT_DISCHARGE/EXPORT_LOAD), size_teu (1 or 2), pool (import/export/other), origin, destination, state |
| Truck | Terminal tractor (resource/entity server) | truck_id, state (idle/travel_loaded/travel_empty/wait_qc/wait_yc), location, assigned_job |
| Berth | Quay berth slot (resource) | berth_id, length_m, occupied_by |
| QC | Quay crane (resource) | qc_id, state (idle/busy/blocked_waiting_truck), assigned_ship |
| YC/handler | Yard handling resource in pool (resource) | pool, server_id, state (idle/busy) |

## 4. Resources and capacities (baseline)

| Resource | Baseline capacity | Source / tag | Notes |
|---|---:|---|---|
| Berths | 3 (0-125,125-300,300-525 m) | ALX-2 Fig.5 / PUB-PARAM | Visual ranges; modeled as 3 slots with lengths. |
| Quay cranes (QC) | 5, pooled | ALX-1/ALX-2 / REAL | Max per ship = parameter (default 3, sens. 2/4) (D-010). |
| Terminal tractors (trucks) | 25, pooled | ALX-1/ALX-2 / REAL | Horizontal transport only (D-008/D-015). |
| Import yard RTGs | 6 | ALX-2 Table 3 / PUB-PARAM | Pool for discharged import containers. |
| Export yard RTGs | 2 | ALX-2 Table 3 / PUB-PARAM | Pool for export containers to be loaded. |
| Other handling pool | 2 servers (top-lift/empty-handler abstraction) | ALX-2 Table 3 / PUB-PARAM | Handles reefer/empty/hazardous/special share as simplified pool. |
| Yard storage capacity | 15,666 TEU total | ALX-1 Table I / REAL | Context/bound only; no slot-level model. |

## 5. State variables

- `t` = simulation clock (minutes).
- `Q_berth` = FIFO queue of ships waiting for berth (FCFS).
- `B_k` = berth occupancy/status (free/busy, ship id).
- `Q_qc` = ships/jobs waiting for QC assignment or QC service.
- `Q_yard[pool]` = containers waiting for yard handling in pool p ∈ {import, export, other}.
- `Q_truck` = container jobs waiting for an available truck.
- `Truck_state[i]` = {idle, enroute_to_quay, at_quay, enroute_to_yard, at_yard, waiting_qc, waiting_yc}.
- `QC_state[j]` = {idle, busy_move, blocked_no_truck}.
- `YC_state[p,m]` = {idle, busy_move, starved_no_truck}.
- `WIP_quay`, `WIP_travel`, `WIP_yard` = containers in quay/travel/yard stages.
- `N_discharged(ship)`, `N_loaded(ship)` = completed container moves per ship.
- Cumulative counters for throughput, waits, busy times, blocking times, queue lengths.

## 6. Process flow (tandem line with blocking)

### Discharge (import) flow
1. Ship arrives -> joins berth queue if no feasible berth.
2. Berth becomes available -> ship berths (FCFS). Assign QCs (up to max-per-ship, limited by availability and berth/ship-length feasibility).
3. For each discharge container job: QC picks container from ship (QC service time = handling + move components, PUB-PARAM/BORROWED structure; calibrated for Alexandria).
4. QC needs truck to place/release container: if no truck available, **QC blocks** (blocked waiting for truck).
5. Truck receives container, travels quay->yard (travel time = distance/speed + fixed hook-up/handling time; D-012). Only travel part scales in S4.
6. Truck arrives at yard pool; if yard crane/server busy, **truck waits (blocked in yard queue)**.
7. Yard crane stacks container (YC service time). Container leaves system/WIP as stacked import.
8. Truck becomes idle or is dispatched to next job; if no job, returns/parks (empty travel modeled as needed).

### Load (export/other) flow (reverse)
1. Export/other container is requested for loading (from ship load plan/worklist).
2. Yard crane retrieves container when available; if no truck, container/job waits (YC can become starved of productive outbound truck interaction depending on control logic).
3. Truck travels yard->quay.
4. If QC not ready, truck waits at quay.
5. QC loads container onto ship; completion increments ship loaded count.

Ship departs when all discharge and load container jobs complete and QCs are released.

## 7. Blocking / starvation rules (explicit)

These are the tandem-line blocking rules to implement (per assignment):

- **QC blocked (Blocking-After-Service / BAS style):** a QC completes a handling motion but cannot release/receive a container because no truck is available at the transfer point. QC enters `blocked_no_truck` and stops productive work; blocking time is recorded.
- **Truck blocked at yard:** truck arrives at destination yard pool but no YC/server is free; truck waits in `Q_yard[pool]` (truck busy/waiting, not transporting).
- **Truck blocked at quay:** truck arrives at quay for load/discharge transfer but QC is busy or transfer point unavailable; truck waits in quay queue.
- **YC starvation:** yard crane/server is idle because no truck/container job has arrived (recorded as idle/starved time, distinct from busy).
- **QC starvation:** QC is idle because no truck is available to bring export container / remove import container (depending on direction), or no work remains.
- **Finite-capacity rule:** no buffer beyond physical/resource limits. Transfer requires both crane-side and truck-side availability (rendezvous). Jobs cannot advance to next stage until the next resource accepts them.

Implementation note (Phase 4): blocking is modeled with explicit resource requests/queues (SimPy capacity-limited resources/stores or equivalent event logic), not infinite buffers.

## 8. Event graph (conceptual)

Events (nodes) and scheduling/trigger edges:

1. **ShipArrival** - generates next arrival (4-week stochastic mode) or reads next real ship (replay mode); enqueues ship; schedules `TryBerth`.
2. **TryBerth** - condition: berth and at least 1 QC available and ship waiting; allocates berth/QCs; schedules `BerthStart`.
3. **BerthStart** - records wait; creates discharge/load container jobs; schedules initial `QCStartMove` attempts.
4. **QCStartMove** - condition: QC assigned, job available, transfer feasible; schedules `QCFinishMove` after QC cycle time.
5. **QCFinishMove** - if truck available at transfer, schedules `TruckDepartQuay`; else set QC blocked and schedule `TruckArriveForQC` when truck assigned.
6. **TruckAssigned** - dispatch decision (baseline pooled FCFS; S5 integrated); schedules `TruckArriveQuay` or `TruckArriveYard` depending on location.
7. **TruckDepartQuay** - schedules `TruckArriveYard` after travel+handling time.
8. **TruckArriveYard** - if YC free, schedules `YCStartMove`; else enters yard queue.
9. **YCStartMove** - schedules `YCFinishMove` after YC cycle time.
10. **YCFinishMove** - releases yard resource; schedules next `YCStartMove` if queued; schedules `TruckDepartYard` or completes import job.
11. **TruckDepartYard** - schedules `TruckArriveQuay` after travel+handling time (for export/load direction) or becomes idle/redispatched.
12. **JobComplete** - updates ship counters; if ship done, schedules `ShipDepart`.
13. **ShipDepart** - releases berth and QCs; schedules `TryBerth`.

See `docs/diagrams/event_graph.dot` (rendered to SVG/PNG if Graphviz available; DOT is authoritative).

## 9. Assumptions and simplifications (tagged)

- **A1 (REAL/PUB-PARAM):** 3 berths, 5 QCs, 25 tractors, 8 RTGs, top-lift/side spreaders as in ALX-1/2.
- **A2 (ASSUMED):** Container job = container move (not individual lift-step simulation) for Alexandria main model. Crane cycle-time distribution calibrated to match PUB-SIM moves/h.
- **A3 (ASSUMED, D-012):** Travel time = fixed handling/hook-up + distance/speed. Distances assumed; 300/400 m/min borrowed from Taranto. Only travel scales in S4.
- **A4 (ASSUMED, D-010):** Max QCs/ship default 3, parameterized; constrained by availability and ship/berth length heuristic.
- **A5 (ASSUMED):** Pool assignment by move direction: discharge -> import pool (default) / other pool by share; load -> export pool / other pool by share. Shares parameterized; default based on real container mix where possible.
- **A6 (MISSING):** No pre-berth arrival times; replay uses operation starts. Generated arrivals use Erlang(k=3,scale=282.27) (D-006).
- **A7 (ASSUMED):** No breakdowns, no shifts, continuous operation.
- **A8 (ASSUMED):** 20ft/40ft mix generated (D-007b); moves counted in containers, TEU reported separately.
- **A9 (ASSUMED):** TEU per generated ship clamped near observed 105-1,793 unless sensitivity extension is explicitly enabled and documented.

## 10. KPI mapping

| KPI | How computed |
|---|---|
| Berth occupancy | sum(berth busy time) / (num_berths * horizon) |
| Ship service time | departure_time - berth_start_time (operation/service; waiting reported separately as simulated) |
| Ship waiting time (simulated only) | berth_start_time - arrival_time |
| QC utilization | sum(QC busy time) / (num_QCs * horizon) |
| YC utilization (by pool/overall) | sum(YC busy time) / (pool servers * horizon) |
| Truck utilization | sum(truck active+travel+handling time) / (num_trucks * horizon) |
| QC waiting for trucks (blocking) | sum(time QC blocked_no_truck) |
| Container throughput | completed TEU per week; completed container moves/hour |
| Ship queue length | time-average and max of Q_berth |

## 11. Verification/validation hooks (for Phases 5-6)

- Conservation: discharged containers = stacked import + in-transfer; loaded = retrieved + in-transfer + on-ship.
- Resource bounds: busy/blocked counts never exceed capacities.
- Deterministic hand-check case.
- Little's law checks on queues.
- Alexandria replay: 12 real ships, compare per-ship operation time and weekly TEU (REAL).
- Taranto cross-check: 1 ship, 4 QC, 20 trailers, 1300 TEU, published triangulars (PUB-PARAM) - compare STT to ~898 min / 891-902 range as cross-check only.

## 12. Diagrams

- `docs/diagrams/event_graph.dot` - event graph with conditions.
- `docs/diagrams/tandem_blocking.dot` - tandem line / blocking schematic.
- `docs/diagrams/render_diagrams.py` - renders DOT to SVG (and PNG if dot installed); also writes a text fallback.
- `docs/diagrams/*.svg` / `*.png` - generated if renderer available (DOT always present).
