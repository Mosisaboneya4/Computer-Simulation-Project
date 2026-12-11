"""Discrete-event simulation model (SimPy).

Implements tandem quay-yard flow with explicit blocking.
- Moves are counted in CONTAINERS (D-007). Throughput also reported in TEU.
- Truck carries 1 container per trip (D-019).
- Yard pools: import/export/other (D-011/D-016/D-018).
- QC max per ship parameterized (D-010/D-020).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Optional

import numpy as np
import simpy

from .config import TerminalConfig
from .entities import Ship, ContainerJob
from .inputs import RandomStreams, sample_distribution
from .kpis import ReplicationKPIs


@dataclass
class Stats:
    # time-weighted / cumulative
    qc_busy_min: float = 0.0
    qc_blocked_min: float = 0.0  # discharge: QC held but waiting for truck (true blocking minutes)
    qc_starvation_min: float = 0.0  # load-side: waiting for container delivery/QC slot (job-wait minutes) - diagnostic
    qc_assigned_min: float = 0.0   # total QC-held/assigned minutes (busy + blocked/waiting while assigned)
    qc_assigned_wait_min: float = 0.0  # QC assigned but waiting for container/truck (bounded component)
    truck_busy_min: float = 0.0
    truck_travel_min: float = 0.0
    truck_wait_qc_min: float = 0.0
    truck_wait_yc_min: float = 0.0
    yc_busy_min: dict[str, float] = field(default_factory=lambda: {"import": 0.0, "export": 0.0, "other": 0.0})
    berth_busy_min: float = 0.0
    ship_queue_area: float = 0.0  # integral of queue length
    ship_queue_last_t: float = 0.0
    ship_queue_len: int = 0
    ship_queue_max: int = 0
    ship_queue_events: list[tuple[float, int]] = field(default_factory=list)
    completed_containers: int = 0
    completed_teu: float = 0.0
    completed_discharge_containers: int = 0
    completed_load_containers: int = 0
    ships_arrived: int = 0
    ships_served: int = 0
    resource_state_minutes: dict[str, dict[str, float]] = field(default_factory=dict)
    resource_wait_minutes: dict[str, float] = field(default_factory=dict)

    def update_queue(self, t: float, delta: int) -> None:
        self.ship_queue_area += self.ship_queue_len * max(0.0, t - self.ship_queue_last_t)
        self.ship_queue_last_t = t
        self.ship_queue_len += delta
        self.ship_queue_events.append((float(t), int(self.ship_queue_len)))
        self.ship_queue_max = max(self.ship_queue_max, self.ship_queue_len)

    def queue_stats_window(self, start: float, end: float) -> tuple[float, int]:
        """Time-average and maximum queue length inside [start, end]."""
        if end <= start:
            return 0.0, 0
        # Events are appended in simulation order.  Do not sort by (time, value):
        # a +1/-1 pair at the same instant must keep its insertion order.
        events = list(self.ship_queue_events)
        # find the queue length in force at ``start``
        length = 0
        for time, value in events:
            if time <= start:
                length = value
            else:
                break
        area = 0.0
        cursor = start
        maximum = length
        for time, value in events:
            if time <= start:
                continue
            if time >= end:
                break
            area += length * (time - cursor)
            cursor = time
            length = value
            maximum = max(maximum, length)
        area += length * (end - cursor)
        return area / (end - start), maximum


class TerminalModel:
    def __init__(self, config: TerminalConfig, replication: int = 0):
        self.cfg = config
        self.replication = replication
        self.seed = config.sim.master_seed + replication
        self.streams = RandomStreams(self.seed)
        self.env = simpy.Environment()
        # Resources
        self.berth = simpy.Resource(self.env, capacity=config.berths.count)
        self.qc_pool = simpy.PriorityResource(self.env, capacity=config.qc.count)
        self.truck_pool = simpy.PriorityResource(self.env, capacity=config.trucks.count)
        self.yard_pools = {
            name: simpy.PriorityResource(self.env, capacity=pool.servers)
            for name, pool in config.yard.pools.items()
        }
        self.stats = Stats()
        self.ships: list[Ship] = []
        self.resource_capacities = {
            "berth": config.berths.count,
            "qc": config.qc.count,
            "truck": config.trucks.count,
            **{f"yc.{name}": pool.servers for name, pool in config.yard.pools.items()},
        }
        self.resource_counts = {name: 0 for name in self.resource_capacities}
        self.stats.resource_state_minutes = {
            name: {"busy": 0.0, "blocked": 0.0, "idle": 0.0}
            for name in self.resource_capacities
        }
        self.stats.resource_wait_minutes = {name: 0.0 for name in self.resource_capacities}
        self.resource_wait_by_ship: dict[tuple[str, int], float] = {}
        self.resource_audit_events: list[dict[str, Any]] = []
        self._active_resource_holds: dict[int, dict[str, Any]] = {}
        self.resource_state_minutes_by_ship: dict[tuple[str, int], dict[str, float]] = {}
        self.qc_held_by_ship: dict[int, int] = {}
        self.qc_ship_count_timeline: list[tuple[float, int, int]] = []
        self._job_counter = 0
        self._ship_counter = 0
        self.timeline: list[dict[str, Any]] = []
        # streams
        self.rng_inter = self.streams.stream("ship_interarrival")
        self.rng_teu = self.streams.stream("ship_total_teu")
        self.rng_discharge = self.streams.stream("ship_discharge_ratio")
        self.rng_length = self.streams.stream("ship_length")
        self.rng_mix = self.streams.stream("container_20_40_mix")
        self.rng_qc = self.streams.stream("qc_handle")
        self.rng_travel = self.streams.stream("truck_travel")
        self.rng_yc = self.streams.stream("yc_handle")
        self.rng_cat = self.streams.stream("container_category")

    def _audit_acquire(
        self, resource: str, req: Any, ship_id: int, wait_start: float,
    ) -> int:
        count = self.resource_counts[resource] + 1
        capacity = self.resource_capacities[resource]
        if count < 0 or count > capacity:
            raise AssertionError(f"{resource} occupancy {count} outside [0, {capacity}]")
        self.resource_counts[resource] = count
        waited = float(self.env.now - wait_start)
        self.stats.resource_wait_minutes[resource] += waited
        key_by_ship = (resource, ship_id)
        self.resource_wait_by_ship[key_by_ship] = self.resource_wait_by_ship.get(key_by_ship, 0.0) + waited
        token = id(req)
        if token in self._active_resource_holds:
            raise AssertionError(f"duplicate active resource request: {resource}")
        self._active_resource_holds[token] = {
            "resource": resource,
            "ship_id": ship_id,
            "state": "busy",
            "since": self.env.now,
        }
        self.resource_state_minutes_by_ship.setdefault(
            (resource, ship_id), {"busy": 0.0, "blocked": 0.0, "idle": 0.0}
        )
        self.resource_audit_events.append({
            "time": float(self.env.now), "resource": resource, "action": "acquire",
            "ship_id": ship_id, "count": count, "capacity": capacity,
            "hold_id": token,
        })
        if resource == "qc":
            held = self.qc_held_by_ship.get(ship_id, 0) + 1
            self.qc_held_by_ship[ship_id] = held
            self.qc_ship_count_timeline.append((float(self.env.now), ship_id, held))
        return token

    def _audit_transition(self, token: int, state: str) -> None:
        hold = self._active_resource_holds[token]
        now = float(self.env.now)
        elapsed = max(0.0, now - hold["since"])
        self.stats.resource_state_minutes[hold["resource"]][hold["state"]] += elapsed
        self.resource_state_minutes_by_ship[(hold["resource"], hold["ship_id"])][hold["state"]] += elapsed
        hold["state"] = state
        hold["since"] = now
        self.resource_audit_events.append({
            "time": now, "resource": hold["resource"], "action": state,
            "ship_id": hold["ship_id"], "count": self.resource_counts[hold["resource"]],
            "capacity": self.resource_capacities[hold["resource"]],
            "hold_id": token,
        })

    def _audit_release(self, token: int) -> None:
        hold = self._active_resource_holds.pop(token)
        self.stats.resource_state_minutes[hold["resource"]][hold["state"]] += max(
            0.0, float(self.env.now) - hold["since"]
        )
        self.resource_state_minutes_by_ship[(hold["resource"], hold["ship_id"])][hold["state"]] += max(
            0.0, float(self.env.now) - hold["since"]
        )
        resource = hold["resource"]
        count = self.resource_counts[resource] - 1
        if count < 0:
            raise AssertionError(f"{resource} occupancy became negative")
        self.resource_counts[resource] = count
        self.resource_audit_events.append({
            "time": float(self.env.now), "resource": resource, "action": "release",
            "ship_id": hold["ship_id"], "count": count,
            "capacity": self.resource_capacities[resource],
            "hold_id": token,
        })
        if resource == "qc":
            held = self.qc_held_by_ship[hold["ship_id"]] - 1
            if held < 0:
                raise AssertionError("ship QC count became negative")
            self.qc_held_by_ship[hold["ship_id"]] = held
            self.qc_ship_count_timeline.append((float(self.env.now), hold["ship_id"], held))

    def resource_state_minutes_window(self, start: float, end: float) -> dict[str, dict[str, float]]:
        """Exact busy/blocked resource minutes inside [start, end].

        Reconstructs each audited hold from its acquire/transition/release
        events.  This is what makes the fixed warm-up deletion exact for
        utilisation, instead of scaling whole-run busy minutes by the horizon
        ratio.
        """
        result = {
            name: {"busy": 0.0, "blocked": 0.0, "idle": 0.0}
            for name in self.resource_capacities
        }
        holds: dict[int, dict[str, Any]] = {}

        def add(record: dict[str, Any], until: float) -> None:
            left = max(float(record["since"]), float(start))
            right = min(float(until), float(end))
            if right > left:
                result[record["resource"]][record["state"]] += right - left

        for event in self.resource_audit_events:
            hold_id = event.get("hold_id")
            if hold_id is None:
                continue
            action = event["action"]
            if action == "acquire":
                holds[hold_id] = {
                    "resource": event["resource"],
                    "state": "busy",
                    "since": float(event["time"]),
                }
            elif action in ("busy", "blocked", "idle"):
                record = holds.get(hold_id)
                if record is None:
                    continue
                add(record, float(event["time"]))
                record["state"] = action
                record["since"] = float(event["time"])
            elif action == "release":
                record = holds.pop(hold_id, None)
                if record is not None:
                    add(record, float(event["time"]))
        return result

    def container_flow_counts(self) -> dict[str, int]:
        """Return conservation counts at the current simulation time."""
        discharge = [job for ship in self.ships for job in ship.discharge_jobs]
        load = [job for ship in self.ships for job in ship.load_jobs]
        unloaded = sum(job.qc_end_min is not None for job in discharge)
        stacked = sum(job.yard_end_min is not None for job in discharge)
        retrieved = sum(job.yard_end_min is not None for job in load)
        loaded = sum(job.qc_end_min is not None for job in load)
        return {
            "discharge_unloaded": unloaded,
            "discharge_stacked": stacked,
            "discharge_in_transit": unloaded - stacked,
            "load_retrieved": retrieved,
            "load_loaded": loaded,
            "load_in_transit": retrieved - loaded,
        }

    def qc_hold_minutes_by_ship(self, ship_id: int) -> dict[int, float]:
        """Summarize minutes each number of QCs was held by a ship."""
        ship = next((item for item in self.ships if item.ship_id == ship_id), None)
        if ship is None or ship.berth_start_min is None or ship.berth_end_min is None:
            return {}
        events = sorted(
            (time, count) for time, owner, count in self.qc_ship_count_timeline
            if owner == ship_id
        )
        current = 0
        cursor = ship.berth_start_min
        totals: dict[int, float] = {}
        for time, count in events:
            if time < cursor:
                current = count
                continue
            if time > ship.berth_end_min:
                break
            totals[current] = totals.get(current, 0.0) + time - cursor
            cursor = time
            current = count
        if cursor < ship.berth_end_min:
            totals[current] = totals.get(current, 0.0) + ship.berth_end_min - cursor
        return totals

    # ---------------- random helpers ----------------
    def _expovariate_minutes(self, mean: float) -> float:
        return float(self.rng_inter.exponential(mean))

    def _sample_interarrival(self) -> float:
        if self.cfg.arrival.distribution == "exponential":
            return float(self.rng_inter.exponential(self.cfg.arrival.exponential_mean_min))
        # Erlang(k, scale)
        k = self.cfg.arrival.erlang_k
        scale = self.cfg.arrival.erlang_scale_min
        return float(self.rng_inter.gamma(shape=k, scale=scale))

    def _sample_total_teu(self) -> int:
        # Use empirical bootstrap from real 12 ships by default (robust at small n).
        # If a fitted distribution is requested, sample and clamp.
        dist = self.cfg.ship_size.teu_distribution
        if dist == "empirical_bootstrap":
            vals = [445, 745, 656, 614, 631, 768, 346, 1084, 725, 105, 1619, 1793]
            teu = int(self.rng_teu.choice(vals))
        elif dist == "lognormal":
            # fit-like params from phase2: sigma=0.710091, mu=6.47208
            teu = int(round(float(self.rng_teu.lognormal(mean=6.47208, sigma=0.710091))))
        elif dist == "gamma":
            teu = int(round(float(self.rng_teu.gamma(shape=2.58972, scale=306.694))))
        elif dist == "weibull":
            teu = int(round(892.752 * float(self.rng_teu.weibull(1.75824))))
        else:
            vals = [445, 745, 656, 614, 631, 768, 346, 1084, 725, 105, 1619, 1793]
            teu = int(self.rng_teu.choice(vals))
        teu = max(self.cfg.ship_size.teu_min, min(self.cfg.ship_size.teu_max, teu))
        return teu

    def _sample_discharge_ratio(self) -> float:
        vals = self.cfg.ship_size.discharge_ratio_values
        return float(self.rng_discharge.choice(vals))

    def _sample_twenty_share(self) -> float:
        vals = self.cfg.ship_size.twenty_share_values
        return float(self.rng_mix.choice(vals))

    def _teu_to_containers(self, teu: int, twenty_share: float) -> tuple[int, int, int]:
        """Return (n20, n40, containers) for target TEU.

        We approximate by choosing n40 then n20 so 20*n20? No: 1 TEU=20ft, 2 TEU=40ft.
        TEU = n20 + 2*n40, containers = n20+n40.
        Given twenty_share = n20/containers, solve approximately.
        """
        if teu <= 0:
            return 0, 0, 0
        # from share: n20 = s*n, n40=(1-s)*n, TEU = s*n + 2*(1-s)*n = n*(2-s)
        s = min(0.95, max(0.05, twenty_share))
        n = int(round(teu / (2 - s)))
        n = max(1, n)
        n20 = int(round(s * n))
        n40 = n - n20
        # adjust to hit TEU exactly when possible
        current = n20 + 2 * n40
        # fix by tweaking counts
        while current < teu:
            n40 += 1
            current += 2
        while current > teu + 1 and n40 > 0:
            n40 -= 1
            current -= 2
        while current < teu:
            n20 += 1
            current += 1
        while current > teu and n20 > 0:
            n20 -= 1
            current -= 1
        # if still off by 1 (odd/even), accept small TEU mismatch? better keep TEU exact.
        if current != teu:
            # rebuild exactly
            n40 = teu // 2
            n20 = teu - 2 * n40
        return n20, n40, n20 + n40

    # ---------------- ship generation ----------------
    def load_real_ships(self) -> list[Ship]:
        import pandas as pd
        from pathlib import Path
        path = Path(self.cfg.sim.data_path)
        if not path.is_absolute():
            # resolve relative to cwd
            path = Path.cwd() / path
        df = pd.read_csv(path)
        ships: list[Ship] = []
        base = pd.to_datetime(df["op_start"].iloc[0])
        for _, row in df.iterrows():
            start = pd.to_datetime(row["op_start"])
            arrival_min = float((start - base).total_seconds() / 60.0)
            ship = Ship(
                ship_id=int(row["ship_id"]),
                arrival_min=arrival_min,
                length_m=float(row["ship_length_m"]),
                total_teu=int(row["total_TEU"]),
                discharge_teu=int(row["discharge_TEU"]),
                load_teu=int(row["load_TEU"]),
                discharge_containers=int(row["discharge_20ft"]) + int(row["discharge_40ft"]),
                load_containers=int(row["load_20ft"]) + int(row["load_40ft"]),
                discharge_20ft=int(row["discharge_20ft"]),
                discharge_40ft=int(row["discharge_40ft"]),
                load_20ft=int(row["load_20ft"]),
                load_40ft=int(row["load_40ft"]),
            )
            ships.append(ship)
        return ships

    def generate_stochastic_ships(self) -> list[Ship]:
        horizon = self.cfg.sim.horizon_hours * 60.0
        t = 0.0
        ships = []
        sid = 1
        while True:
            t += self._sample_interarrival()
            if t > horizon:
                break
            total_teu = self._sample_total_teu()
            discharge_ratio = self._sample_discharge_ratio()
            discharge_teu = int(round(total_teu * discharge_ratio))
            discharge_teu = max(1, min(total_teu - 1, discharge_teu))
            load_teu = total_teu - discharge_teu
            twenty_share = self._sample_twenty_share()
            # split 20/40 for discharge and load separately using same share draw
            d20, d40, dcont = self._teu_to_containers(discharge_teu, twenty_share)
            l20, l40, lcont = self._teu_to_containers(load_teu, twenty_share)
            # Ship length: empirical bootstrap from the 12 real lengths, on its
            # own stream so it is not coupled to the container-mix stream.
            length_m = float(self.rng_length.choice(
                [186, 183, 187, 166, 98, 136, 101, 157, 223, 128, 194, 186]
            ))
            ship = Ship(
                ship_id=sid,
                arrival_min=t,
                length_m=length_m,
                total_teu=d20 + 2*d40 + l20 + 2*l40,
                discharge_teu=d20 + 2*d40,
                load_teu=l20 + 2*l40,
                discharge_containers=dcont,
                load_containers=lcont,
                discharge_20ft=d20,
                discharge_40ft=d40,
                load_20ft=l20,
                load_40ft=l40,
            )
            ships.append(ship)
            sid += 1
        return ships

    # ---------------- job creation ----------------
    def _pool_for_job(self, direction: str, is_special: bool) -> str:
        # D-016: full discharge->import, full load->export, empty/reefer/hazardous(any direction)->other
        if is_special:
            return "other"
        return "import" if direction == "discharge" else "export"

    def _make_jobs_for_ship(self, ship: Ship) -> None:
        # assign categories using ALX-2 Table 4 shares (PUB-SIM-derived, ASSUMED) (D-017)
        # Shares by category: import 36.9, export 18.8, empty 27.9, reefer 9.8, hazardous 6.7
        # For discharge containers: split into full-import vs special(reefer/haz/empty)
        # For load containers: split into full-export vs special
        shares = self.cfg.yard
        special_share = shares.empty_share + shares.reefer_share + shares.hazardous_share  # 0.444
        # but routing rule is directional for full, special goes to other regardless of direction.
        # approximate: for discharge, full fraction = import/(import+special?) We use shares to determine special fraction among all moves.
        # Simpler: probability a container is "special" (empty/reefer/hazardous) = (empty+reefer+hazardous)/(total)=0.444
        # and full containers go by direction. This is an ASSUMED mapping (D-017).
        def make(direction: str, n20: int, n40: int) -> list[ContainerJob]:
            jobs = []
            # expand into container units
            sizes = [1] * n20 + [2] * n40
            self.rng_mix.shuffle(sizes)
            for size in sizes:
                self._job_counter += 1
                is_special = float(self.rng_cat.random()) < special_share
                pool = self._pool_for_job(direction, is_special)
                jobs.append(ContainerJob(
                    job_id=self._job_counter,
                    ship_id=ship.ship_id,
                    direction=direction,  # type: ignore[arg-type]
                    pool=pool,  # type: ignore[arg-type]
                    size_teu=size,
                    created_min=self.env.now,
                ))
            return jobs
        ship.discharge_jobs = make("discharge", ship.discharge_20ft, ship.discharge_40ft)
        ship.load_jobs = make("load", ship.load_20ft, ship.load_40ft)
        # recompute counts from actual job lists (keeps consistency)
        ship.discharge_containers = len(ship.discharge_jobs)
        ship.load_containers = len(ship.load_jobs)

    # ---------------- service times ----------------
    def _qc_move_time(self) -> float:
        # CALIBRATION target: net 24-32 moves/h (PUB-SIM). This is the QC crane cycle per container move.
        m = self.cfg.qc.mean_move_min
        scatter = self.cfg.qc.move_scatter_min
        if scatter <= 0.0:
            # Deterministic cycle; no triangular variation
            t = float(m)
        else:
            low = max(0.3, m - scatter)
            high = m + scatter
            t = float(self.rng_qc.triangular(low, m, high))
        # Optional CALIBRATION non-productive gap (idle/shift) - default 0.0; only enable if validation clearly fails.
        gap = float(getattr(self.cfg.qc, 'non_productive_gap_min', 0.0) or 0.0)
        return t + max(0.0, gap)

    def _truck_travel_time(self, pool: str, loaded: bool) -> float:
        dist = {
            "import": self.cfg.trucks.distance_quay_import_m,
            "export": self.cfg.trucks.distance_quay_export_m,
            "other": self.cfg.trucks.distance_quay_other_m,
        }[pool]
        speed = self.cfg.trucks.speed_loaded_m_per_min if loaded else self.cfg.trucks.speed_empty_m_per_min
        # D-019/D-012: only travel component scales with speed (S4). fixed handling is separate.
        speed_factor = getattr(self.cfg.trucks, "speed_multiplier", 1.0)
        base = dist / (speed * speed_factor)
        factor = float(self.rng_travel.triangular(0.9, 1.0, 1.1))
        return base * factor

    def _truck_handling_time(self) -> float:
        # fixed hook-up/transfer handling (does NOT scale with S4 speed)
        return float(self.cfg.trucks.fixed_handling_min_per_end)

    def _yc_move_time(self) -> float:
        # CALIBRATION target: 15-21 moves/h (PUB-SIM). Mean ~3.2 min => 18.75 moves/h.
        m = getattr(self.cfg.yard, "yc_mean_move_min", 3.2)
        return float(self.rng_yc.triangular(max(0.5, m - 1.0), m, m + 1.2))

    def _truck_priority(self, kind: str) -> float:
        """Priority for a truck request (smaller value is served first).

        This is the dispatch policy hook.  The baseline gives a blocked
        discharge QC priority over a load fetch, which is the integrated
        "serve the blocked crane first" rule.  ``fifo`` removes that bias.
        """
        policy = getattr(self.cfg.policy, "truck_dispatch", "discharge_priority")
        if policy == "fifo":
            return float(self.env.now)
        if policy == "load_priority":
            return float(self.env.now - 1000) if kind == "load" else float(self.env.now)
        # discharge_priority (baseline)
        return float(self.env.now - 1000) if kind == "discharge" else float(self.env.now)

    def _qc_token_store(self, ship: Ship, cap: int) -> Optional[simpy.Store]:
        """Create the reserved-QC token store for the static assignment policy."""
        if getattr(self.cfg.policy, "qc_assignment", "dynamic") != "reserve_at_berth":
            return None
        return getattr(ship, "_qc_token_store", None)

    def _reserve_qcs(self, ship: Ship, cap: int) -> Any:
        """Acquire and hold ``cap`` QCs for the whole ship service.

        Yields the SimPy requests; returns (requests, audit_tokens, store).
        The caller must release them after the ship completes.
        """
        requests = [self.qc_pool.request(priority=ship.arrival_min) for _ in range(cap)]
        yield simpy.AllOf(self.env, requests)
        tokens = []
        for request in requests:
            token = self._audit_acquire("qc", request, ship.ship_id, float(self.env.now))
            self._audit_transition(token, "idle")
            tokens.append(token)
        store = simpy.Store(self.env, capacity=cap)
        for token in tokens:
            store.put(token)
        ship._qc_token_store = store  # type: ignore[attr-defined]
        return requests, tokens, store

    # ---------------- core processes ----------------
    def run(self, ships: Optional[list[Ship]] = None) -> ReplicationKPIs:
        if ships is not None:
            ships = list(ships)
        elif self.cfg.arrival.mode == "replay":
            ships = self.load_real_ships()
        else:
            ships = self.generate_stochastic_ships()
        self.ships = ships
        procs = [self.env.process(self.ship_process(ship)) for ship in ships]
        interval = float(getattr(self.cfg.sim, "timeline_interval_min", 0.0) or 0.0)
        if interval > 0.0:
            self.env.process(self._sample_timeline(interval))
        # D-023: replay runs are terminating (until last ship departs).
        if self.cfg.arrival.mode == "replay":
            self.env.run(until=simpy.AllOf(self.env, procs))
        else:
            horizon = self.cfg.sim.horizon_hours * 60.0
            self.env.run(until=horizon)
        return self._collect_kpis()

    def _sample_timeline(self, interval_min: float) -> Any:
        """Record demo snapshots (disabled unless ``timeline_interval_min`` > 0)."""
        while True:
            counts: dict[str, dict[str, int]] = {}
            for hold in self._active_resource_holds.values():
                bucket = counts.setdefault(
                    hold["resource"], {"busy": 0, "blocked": 0, "idle": 0}
                )
                bucket[hold["state"]] = bucket.get(hold["state"], 0) + 1
            self.timeline.append({
                "time_min": float(self.env.now),
                "time_hours": float(self.env.now) / 60.0,
                "queue": int(self.stats.ship_queue_len),
                "qc_busy": int(counts.get("qc", {}).get("busy", 0)),
                "qc_blocked": int(counts.get("qc", {}).get("blocked", 0)),
                "qc_idle": int(counts.get("qc", {}).get("idle", 0)),
                "truck_busy": int(counts.get("truck", {}).get("busy", 0)),
                "truck_blocked": int(counts.get("truck", {}).get("blocked", 0)),
                "berth_busy": int(counts.get("berth", {}).get("busy", 0)),
                "yc_busy": int(sum(
                    value.get("busy", 0)
                    for name, value in counts.items() if name.startswith("yc.")
                )),
            })
            yield self.env.timeout(interval_min)

    def ship_process(self, ship: Ship) -> Any:
        # wait until arrival
        delay = max(0.0, ship.arrival_min - self.env.now)
        if delay > 0:
            yield self.env.timeout(delay)
        self.stats.ships_arrived += 1
        self.stats.update_queue(self.env.now, +1)
        # request berth (FCFS)
        berth_wait_start = self.env.now
        with self.berth.request() as berth_req:
            yield berth_req
            berth_audit = self._audit_acquire("berth", berth_req, ship.ship_id, berth_wait_start)
            self.stats.update_queue(self.env.now, -1)
            ship.berth_start_min = self.env.now
            # QC cap per ship (D-020)
            cap = self._qc_cap_for_ship(ship)
            ship.assigned_qcs = list(range(cap))  # logical cap; actual acquisition is per-job
            reserved = getattr(self.cfg.policy, "qc_assignment", "dynamic") == "reserve_at_berth"
            qc_requests: list[Any] = []
            qc_tokens: list[int] = []
            token_store: Optional[simpy.Store] = None
            ship_qc_limiter: Optional[simpy.Resource] = None
            if reserved:
                reserve_n = max(1, min(cap, int(self.cfg.qc.reserved_per_ship)))
                qc_requests, qc_tokens, token_store = yield from self._reserve_qcs(ship, reserve_n)
            else:
                ship_qc_limiter = simpy.Resource(self.env, capacity=cap)
            # build jobs
            self._make_jobs_for_ship(ship)
            # spawn job processes
            procs = []
            if self.cfg.policy.discharge_load_concurrency:
                # Both directions share per-ship/global QC capacity. Load jobs
                # pull a truck only when a QC is ready (tandem line with blocking).
                for job in ship.discharge_jobs:
                    procs.append(self.env.process(
                        self._discharge_job_process(ship, job, ship_qc_limiter, token_store)
                    ))
                for job in ship.load_jobs:
                    procs.append(self.env.process(
                        self._load_job_process(ship, job, ship_qc_limiter, token_store)
                    ))
            else:
                # discharge then load (D-021 sensitivity)
                dprocs = [
                    self.env.process(self._discharge_job_process(ship, job, ship_qc_limiter, token_store))
                    for job in ship.discharge_jobs
                ]
                if dprocs:
                    yield simpy.AllOf(self.env, dprocs)
                procs = [
                    self.env.process(self._load_job_process(ship, job, ship_qc_limiter, token_store))
                    for job in ship.load_jobs
                ]
            if procs:
                yield simpy.AllOf(self.env, procs)
            # Static assignment: QCs are held for the whole ship service and
            # released only now. Dynamic assignment releases them per job.
            for token, request in zip(qc_tokens, qc_requests):
                self._audit_release(token)
                self.qc_pool.release(request)
            ship.berth_end_min = self.env.now
            self.stats.ships_served += 1
            berth_time = (ship.berth_end_min - ship.berth_start_min)
            self.stats.berth_busy_min += berth_time
            self._audit_release(berth_audit)

    def _qc_cap_for_ship(self, ship: Ship) -> int:
        # D-020: max(1, min(param_max_qcs, floor(ship_length_m/L_qc))).
        # QCs may join later up to cap as they become idle (modeled by acquiring from global pool on demand up to cap).
        if not self.cfg.qc.length_cap_enabled:
            return min(self.cfg.qc.max_per_ship, self.cfg.qc.count)
        if getattr(self.cfg.qc, "stochastic_qc_per_ship", False):
            probabilities = getattr(self.cfg.qc, "qc_per_ship_probabilities", [1.0, 0.0, 0.0])
            draw = float(self.rng_mix.random())
            cumulative = 0.0
            stochastic_count = 1
            for count, probability in enumerate(probabilities, start=1):
                cumulative += float(probability)
                if draw < cumulative:
                    stochastic_count = count
                    break
            return min(stochastic_count, self.cfg.qc.count)
        by_length = int(math.floor(ship.length_m / self.cfg.qc.length_threshold_m))
        by_length = max(1, by_length)
        n = min(self.cfg.qc.max_per_ship, by_length)
        return max(1, n)

    def _discharge_qc_transfer(self, ship: Ship, job: ContainerJob,
                               qc_state_token: int | None) -> Any:
        """QC move + truck handoff.  Returns (truck_req, truck_audit).

        ``qc_state_token`` is an audit hold that is transitioned busy/blocked;
        releasing it is the caller's responsibility (dynamic assignment) or it
        stays held for the ship (static assignment).
        """
        move_t = self._qc_move_time()
        job.qc_start_min = self.env.now
        yield self.env.timeout(move_t)
        self.stats.qc_busy_min += move_t
        # The QC cannot release the container without a truck: explicit blocking.
        truck_req = self.truck_pool.request(priority=self._truck_priority("discharge"))
        req_time = self.env.now
        if qc_state_token is not None:
            self._audit_transition(qc_state_token, "blocked")
        yield truck_req
        truck_audit = self._audit_acquire("truck", truck_req, ship.ship_id, req_time)
        wait = self.env.now - req_time
        if wait > 0:
            self.stats.qc_blocked_min += wait
        if qc_state_token is not None:
            self._audit_transition(qc_state_token, "busy")
        ht = self._truck_handling_time()
        yield self.env.timeout(ht)
        self.stats.qc_busy_min += ht
        self.stats.truck_busy_min += ht
        job.qc_end_min = self.env.now
        job.truck_pickup_min = self.env.now
        return truck_req, truck_audit

    def _discharge_job_process(self, ship: Ship, job: ContainerJob,
                               ship_qc_limiter: simpy.Resource | None,
                               token_store: simpy.Store | None = None) -> Any:
        if token_store is not None:
            token = yield token_store.get()
            self._audit_transition(token, "busy")
            truck_req, truck_audit = yield from self._discharge_qc_transfer(ship, job, token)
            self._audit_transition(token, "idle")
            token_store.put(token)
        else:
            # Acquire per-ship QC slot (cap) then a global QC.
            with ship_qc_limiter.request() as slot:
                yield slot
                qc_wait_start = self.env.now
                with self.qc_pool.request(priority=ship.arrival_min) as qc_req:
                    yield qc_req
                    qc_audit = self._audit_acquire("qc", qc_req, ship.ship_id, qc_wait_start)
                    try:
                        truck_req, truck_audit = yield from self._discharge_qc_transfer(
                            ship, job, qc_audit
                        )
                    finally:
                        self._audit_release(qc_audit)
                # QC released here (after handoff).
        # Truck delivery continues, but this process waits for it so ship completion is accurate.
        yield self.env.process(self._truck_discharge_delivery(ship, job, truck_req, truck_audit))

    def _load_pull_after_qc(self, ship: Ship, job: ContainerJob, qc_state_token: int) -> Any:
        """Pull dispatch: the assigned QC waits while a truck fetches the box."""
        wait_start = self.env.now
        self._audit_transition(qc_state_token, "blocked")
        truck_req = self.truck_pool.request(priority=self._truck_priority("load"))
        truck_wait_start = self.env.now
        yield truck_req
        truck_audit = self._audit_acquire("truck", truck_req, ship.ship_id, truck_wait_start)
        try:
            # travel empty to yard
            travel_to_yard = self._truck_travel_time(job.pool, loaded=False)
            yield self.env.timeout(travel_to_yard)
            self.stats.truck_busy_min += travel_to_yard
            self.stats.truck_travel_min += travel_to_yard
            # yard service
            yr = self.yard_pools[job.pool].request(priority=self.env.now)
            yreq_t = self.env.now
            self._audit_transition(truck_audit, "blocked")
            yield yr
            yc_audit = self._audit_acquire(f"yc.{job.pool}", yr, ship.ship_id, yreq_t)
            self._audit_transition(truck_audit, "busy")
            ywait = self.env.now - yreq_t
            if ywait > 0:
                self.stats.truck_wait_yc_min += ywait
            yt = self._yc_move_time()
            job.yard_start_min = self.env.now
            yield self.env.timeout(yt)
            job.yard_end_min = self.env.now
            self.stats.yc_busy_min[job.pool] = self.stats.yc_busy_min.get(job.pool, 0.0) + yt
            self._audit_release(yc_audit)
            ht_y = self._truck_handling_time()
            yield self.env.timeout(ht_y)
            self.stats.truck_busy_min += ht_y
            self.yard_pools[job.pool].release(yr)
            # travel loaded to quay
            travel = self._truck_travel_time(job.pool, loaded=True)
            yield self.env.timeout(travel)
            self.stats.truck_busy_min += travel
            self.stats.truck_travel_min += travel
        finally:
            self._audit_release(truck_audit)
            self.truck_pool.release(truck_req)

        # Truck has delivered the container; the QC can now work.
        qc_wait = self.env.now - wait_start
        if qc_wait > 0:
            self.stats.qc_starvation_min += qc_wait  # QC held waiting for the load box
        self._audit_transition(qc_state_token, "busy")
        job.truck_pickup_min = self.env.now
        ht_q = self._truck_handling_time()
        yield self.env.timeout(ht_q)
        self.stats.qc_busy_min += ht_q
        move_t = self._qc_move_time()
        job.qc_start_min = self.env.now
        yield self.env.timeout(move_t)
        job.qc_end_min = self.env.now
        self.stats.qc_busy_min += move_t
        job.complete_min = self.env.now
        ship.load_done += 1
        self.stats.completed_containers += 1
        self.stats.completed_teu += job.size_teu
        self.stats.completed_load_containers += 1

    def _load_job_process(self, ship: Ship, job: ContainerJob,
                          ship_qc_limiter: simpy.Resource | None,
                          token_store: simpy.Store | None = None) -> Any:
        if getattr(self.cfg.policy, "load_dispatch", "push") == "push":
            yield from self._load_job_process_push(
                ship, job, ship_qc_limiter, token_store
            )
            return

        if token_store is not None:
            token = yield token_store.get()
            yield from self._load_pull_after_qc(ship, job, token)
            self._audit_transition(token, "idle")
            token_store.put(token)
        else:
            with ship_qc_limiter.request() as slot:
                yield slot
                qc_wait_start = self.env.now
                with self.qc_pool.request(priority=ship.arrival_min) as qc_req:
                    yield qc_req
                    qc_audit = self._audit_acquire("qc", qc_req, ship.ship_id, qc_wait_start)
                    try:
                        yield from self._load_pull_after_qc(ship, job, qc_audit)
                    finally:
                        self._audit_release(qc_audit)

    def _load_job_process_push(self, ship: Ship, job: ContainerJob,
                               ship_qc_limiter: simpy.Resource | None,
                               token_store: simpy.Store | None = None) -> Any:
        """Prefetch the export box, then acquire a QC (dynamic or reserved)."""
        delivery = simpy.Store(self.env, capacity=1)
        self.env.process(self._truck_load_delivery(ship, job, delivery))
        wait_start = self.env.now
        _ = yield delivery.get()
        if token_store is not None:
            token = yield token_store.get()
            self._audit_transition(token, "busy")
            job.truck_pickup_min = self.env.now
            ht_q = self._truck_handling_time()
            yield self.env.timeout(ht_q)
            self.stats.qc_busy_min += ht_q
            move_t = self._qc_move_time()
            job.qc_start_min = self.env.now
            yield self.env.timeout(move_t)
            job.qc_end_min = self.env.now
            self.stats.qc_busy_min += move_t
            self._audit_transition(token, "idle")
            token_store.put(token)
        else:
            if ship_qc_limiter is None:
                raise RuntimeError("push dispatch needs a QC limiter or reserved tokens")
            with ship_qc_limiter.request() as slot:
                yield slot
                qc_wait_start = self.env.now
                with self.qc_pool.request(priority=ship.arrival_min) as qc_req:
                    yield qc_req
                    qc_wait = self.env.now - wait_start
                    if qc_wait > 0:
                        self.stats.qc_starvation_min += qc_wait
                    qc_audit = self._audit_acquire("qc", qc_req, ship.ship_id, qc_wait_start)
                    try:
                        job.truck_pickup_min = self.env.now
                        ht_q = self._truck_handling_time()
                        yield self.env.timeout(ht_q)
                        self.stats.qc_busy_min += ht_q
                        move_t = self._qc_move_time()
                        job.qc_start_min = self.env.now
                        yield self.env.timeout(move_t)
                        job.qc_end_min = self.env.now
                        self.stats.qc_busy_min += move_t
                    finally:
                        self._audit_release(qc_audit)
        job.complete_min = self.env.now
        ship.load_done += 1
        self.stats.completed_containers += 1
        self.stats.completed_teu += job.size_teu
        self.stats.completed_load_containers += 1

    def _handle_discharge_job(self, ship: Ship, job: ContainerJob) -> Any:
        # QC picks container from ship
        move_t = self._qc_move_time()
        job.qc_start_min = self.env.now
        yield self.env.timeout(move_t)
        self.stats.qc_busy_min += move_t
        # Need truck to take container away (QC blocks if none) - blocking rule
        truck_req = self.truck_pool.request(priority=self.env.now)
        req_time = self.env.now
        yield truck_req
        wait = self.env.now - req_time
        if wait > 0:
            self.stats.qc_blocked_min += wait
        # Transfer to truck (QC + truck both occupied)
        ht = self._truck_handling_time()
        yield self.env.timeout(ht)
        self.stats.qc_busy_min += ht
        self.stats.truck_busy_min += ht
        job.qc_end_min = self.env.now
        job.truck_pickup_min = self.env.now
        # QC free now; truck delivers asynchronously
        self.env.process(self._truck_discharge_delivery(ship, job, truck_req))

    def _handle_load_job(self, ship: Ship, job: ContainerJob) -> Any:
        # Container already delivered to quay by truck (job in l_store). Truck is waiting, holding container.
        job.truck_pickup_min = self.env.now
        ht_q = self._truck_handling_time()
        yield self.env.timeout(ht_q)
        self.stats.qc_busy_min += ht_q
        self.stats.truck_busy_min += ht_q
        # release truck after handoff
        truck_req = job.__dict__.pop('_truck_req', None)
        if truck_req is not None:
            self.truck_pool.release(truck_req)
        # QC places container on ship
        move_t = self._qc_move_time()
        job.qc_start_min = self.env.now
        yield self.env.timeout(move_t)
        job.qc_end_min = self.env.now
        self.stats.qc_busy_min += move_t
        job.complete_min = self.env.now
        ship.load_done += 1
        self.stats.completed_containers += 1
        self.stats.completed_teu += job.size_teu
        self.stats.completed_load_containers += 1

    def _truck_discharge_delivery(
        self, ship: Ship, job: ContainerJob, truck_req: Any, truck_audit: Optional[int] = None,
    ) -> Any:
        """Asynchronous truck delivery for discharge after QC handoff."""
        if truck_audit is None:
            truck_audit = self._audit_acquire("truck", truck_req, ship.ship_id, self.env.now)
        try:
            # travel loaded to yard
            travel = self._truck_travel_time(job.pool, loaded=True)
            yield self.env.timeout(travel)
            self.stats.truck_busy_min += travel
            self.stats.truck_travel_min += travel
            # yard queue / service
            yr = self.yard_pools[job.pool].request(priority=self.env.now)
            yreq_t = self.env.now
            self._audit_transition(truck_audit, "blocked")
            yield yr
            yc_audit = self._audit_acquire(f"yc.{job.pool}", yr, ship.ship_id, yreq_t)
            self._audit_transition(truck_audit, "busy")
            ywait = self.env.now - yreq_t
            if ywait > 0:
                self.stats.truck_wait_yc_min += ywait
            yt = self._yc_move_time()
            job.yard_start_min = self.env.now
            yield self.env.timeout(yt)
            job.yard_end_min = self.env.now
            self.stats.yc_busy_min[job.pool] = self.stats.yc_busy_min.get(job.pool, 0.0) + yt
            self._audit_release(yc_audit)
            # handling at yard
            ht2 = self._truck_handling_time()
            yield self.env.timeout(ht2)
            self.stats.truck_busy_min += ht2
            self.yard_pools[job.pool].release(yr)
            # return empty
            travel_back = self._truck_travel_time(job.pool, loaded=False)
            yield self.env.timeout(travel_back)
            self.stats.truck_busy_min += travel_back
            self.stats.truck_travel_min += travel_back
        finally:
            self._audit_release(truck_audit)
            self.truck_pool.release(truck_req)
        job.complete_min = self.env.now
        ship.discharge_done += 1
        self.stats.completed_containers += 1
        self.stats.completed_teu += job.size_teu
        self.stats.completed_discharge_containers += 1

    def _truck_load_delivery(self, ship: Ship, job: ContainerJob, delivery: simpy.Store) -> Any:
        """Truck fetches export/other container from yard and delivers to quay buffer for QC loading."""
        request_start = self.env.now
        truck_req = self.truck_pool.request(priority=self._truck_priority("load"))
        yield truck_req
        truck_audit = self._audit_acquire("truck", truck_req, ship.ship_id, request_start)
        try:
            # travel empty to yard
            travel_to_yard = self._truck_travel_time(job.pool, loaded=False)
            yield self.env.timeout(travel_to_yard)
            self.stats.truck_busy_min += travel_to_yard
            self.stats.truck_travel_min += travel_to_yard
            # yard service
            yr = self.yard_pools[job.pool].request(priority=self.env.now)
            yreq_t = self.env.now
            self._audit_transition(truck_audit, "blocked")
            yield yr
            yc_audit = self._audit_acquire(f"yc.{job.pool}", yr, ship.ship_id, yreq_t)
            self._audit_transition(truck_audit, "busy")
            ywait = self.env.now - yreq_t
            if ywait > 0:
                self.stats.truck_wait_yc_min += ywait
            yt = self._yc_move_time()
            job.yard_start_min = self.env.now
            yield self.env.timeout(yt)
            job.yard_end_min = self.env.now
            self.stats.yc_busy_min[job.pool] = self.stats.yc_busy_min.get(job.pool, 0.0) + yt
            self._audit_release(yc_audit)
            ht_y = self._truck_handling_time()
            yield self.env.timeout(ht_y)
            self.stats.truck_busy_min += ht_y
            self.yard_pools[job.pool].release(yr)
            # travel loaded to quay
            travel = self._truck_travel_time(job.pool, loaded=True)
            yield self.env.timeout(travel)
            self.stats.truck_busy_min += travel
            self.stats.truck_travel_min += travel
            # deliver to quay buffer (truck released; quay buffer is modeled as store capacity via process)
            yield delivery.put(job)
        finally:
            self._audit_release(truck_audit)
            self.truck_pool.release(truck_req)

    # ---------------- KPIs ----------------
    def _collect_kpis(self) -> ReplicationKPIs:
        """Collect KPIs on the measured window.

        Replay: first observed berth start to last observed departure.
        Stochastic: [warm-up end, horizon end].  Resource utilisation is
        integrated from the audit trail inside that window, and throughput is
        the TEU/containers actually completed inside it.  This is exact
        warm-up deletion rather than scaling whole-run totals.
        """
        served_all = [s for s in self.ships if s.berth_end_min is not None]
        stochastic = self.cfg.arrival.mode == "stochastic"
        if stochastic:
            window_start = float(getattr(self.cfg.sim, "warmup_hours", 0.0) * 60.0)
            window_end = float(self.cfg.sim.horizon_hours * 60.0)
            served = [
                s for s in served_all
                if s.berth_start_min is not None
                and s.berth_start_min >= window_start
                and s.berth_end_min <= window_end
            ]
        elif served_all:
            window_start = min(float(s.berth_start_min) for s in served_all)
            window_end = max(float(s.berth_end_min) for s in served_all)
            served = served_all
        else:
            window_start, window_end = 0.0, max(1.0, float(self.env.now))
            served = []

        horizon = max(1.0, window_end - window_start)

        completed_jobs: list[ContainerJob] = []
        for ship in self.ships:
            for job in list(ship.discharge_jobs) + list(ship.load_jobs):
                if job.complete_min is not None and window_start <= job.complete_min <= window_end:
                    completed_jobs.append(job)
        total_teu = float(sum(job.size_teu for job in completed_jobs))
        total_containers = float(len(completed_jobs))
        discharge_completed = float(sum(1 for job in completed_jobs if job.direction == "discharge"))
        load_completed = float(sum(1 for job in completed_jobs if job.direction == "load"))

        service_times = [s.operation_time_min for s in served if s.operation_time_min is not None]
        waits = [s.waiting_time_min for s in served if s.waiting_time_min is not None]
        mean_service = float(np.mean(service_times)) if service_times else 0.0
        median_service = float(np.median(service_times)) if service_times else 0.0
        p90_service = float(np.percentile(service_times, 90)) if service_times else 0.0
        mean_wait = float(np.mean(waits)) if waits else 0.0

        # Berth occupancy: overlap of each service interval with the window.
        berth_busy = 0.0
        for ship in served_all:
            left = max(float(ship.berth_start_min), window_start)
            right = min(float(ship.berth_end_min), window_end)
            if right > left:
                berth_busy += right - left
        berth_occ = berth_busy / (self.cfg.berths.count * horizon)

        state = self.resource_state_minutes_window(window_start, window_end)
        qc_busy = state["qc"]["busy"]
        qc_blocked = state["qc"]["blocked"]
        truck_busy = state["truck"]["busy"]
        truck_blocked = state["truck"]["blocked"]
        qc_capacity_min = self.cfg.qc.count * horizon
        truck_capacity_min = self.cfg.trucks.count * horizon
        yc_caps = {n: p.servers for n, p in self.cfg.yard.pools.items()}
        yc_capacity_min = sum(yc_caps.values()) * horizon
        qc_assigned = qc_busy + qc_blocked
        qc_util = qc_busy / qc_capacity_min if qc_capacity_min > 0 else 0.0
        truck_util = truck_busy / truck_capacity_min if truck_capacity_min > 0 else 0.0
        yc_utils = {
            n: state[f"yc.{n}"]["busy"] / (yc_caps[n] * horizon) if yc_caps[n] > 0 else 0.0
            for n in yc_caps
        }
        yc_total_busy = sum(state[f"yc.{n}"]["busy"] for n in yc_caps)
        yc_total_cap = sum(yc_caps.values())
        yc_overall = yc_total_busy / (yc_total_cap * horizon) if horizon > 0 else 0.0
        qc_blocked_frac = qc_blocked / qc_capacity_min if qc_capacity_min > 0 else 0.0
        qc_assigned_wait_frac = qc_blocked / qc_assigned if qc_assigned > 0 else 0.0

        flow = self.container_flow_counts()
        if flow["discharge_unloaded"] != flow["discharge_stacked"] + flow["discharge_in_transit"]:
            raise AssertionError("discharge container conservation failed")
        if flow["load_retrieved"] != flow["load_loaded"] + flow["load_in_transit"]:
            raise AssertionError("load container conservation failed")

        weeks = horizon / (7 * 24 * 60.0)
        throughput_teu_week = total_teu / weeks if weeks > 0 else 0.0
        throughput_cont_hour = total_containers / (horizon / 60.0)
        mean_queue, max_queue = self.stats.queue_stats_window(window_start, window_end)
        return ReplicationKPIs(
            scenario=self.cfg.sim.scenario_name,
            replication=self.replication,
            seed=self.seed,
            horizon_min=horizon,
            ships_served=len(served),
            ships_arrived=self.stats.ships_arrived,
            total_teu=total_teu,
            total_containers=total_containers,
            discharge_containers=discharge_completed,
            load_containers=load_completed,
            throughput_teu_per_week=throughput_teu_week,
            throughput_containers_per_hour=throughput_cont_hour,
            mean_ship_service_time_min=mean_service,
            median_ship_service_time_min=median_service,
            p90_ship_service_time_min=p90_service,
            mean_ship_waiting_time_min=mean_wait,
            berth_occupancy=berth_occ,
            qc_utilization=qc_util,
            yc_utilization_overall=yc_overall,
            yc_utilization_import=yc_utils.get("import", 0.0),
            yc_utilization_export=yc_utils.get("export", 0.0),
            yc_utilization_other=yc_utils.get("other", 0.0),
            truck_utilization=truck_util,
            qc_blocked_time_min_total=qc_blocked,
            qc_blocked_fraction=qc_blocked_frac,
            qc_assigned_time_min_total=qc_assigned,
            qc_assigned_wait_fraction=qc_assigned_wait_frac,
            qc_busy_min_total=qc_busy,
            qc_idle_min_total=max(0.0, qc_capacity_min - qc_assigned),
            qc_waiting_min_total=self.stats.resource_wait_minutes["qc"],
            truck_waiting_for_yc_min_total=self.stats.truck_wait_yc_min,
            job_waiting_for_truck_min_total=self.stats.resource_wait_minutes["truck"],
            qc_starvation_time_min_total=qc_blocked,
            qc_starvation_fraction=qc_assigned_wait_frac,
            qc_starvation_diagnostic_min_total=self.stats.qc_starvation_min,
            qc_waiting_for_resource_min_total=self.stats.resource_wait_minutes["qc"],
            truck_busy_min_total=truck_busy,
            truck_blocked_min_total=truck_blocked,
            truck_idle_min_total=max(0.0, truck_capacity_min - truck_busy - truck_blocked),
            truck_waiting_min_total=self.stats.resource_wait_minutes["truck"],
            yc_busy_min_total=yc_total_busy,
            yc_blocked_min_total=0.0,
            yc_idle_min_total=max(0.0, yc_capacity_min - yc_total_busy),
            yc_waiting_min_total=sum(
                self.stats.resource_wait_minutes[f"yc.{name}"] for name in self.cfg.yard.pools
            ),
            mean_ship_queue_length=mean_queue,
            max_ship_queue_length=max_queue,
            notes=(
                f"window_min={horizon:.1f}; qc_busy_min={qc_busy:.1f}; qc_blocked_min={qc_blocked:.1f}; "
                f"qc_assigned_wait_fraction={qc_assigned_wait_frac:.4f}; "
                f"load_job_wait_diagnostic_min={self.stats.qc_starvation_min:.1f} (not a resource fraction). "
                f"resource_waiting_min(qc=jobs_waiting_for_QC/"
                f"truck=jobs_waiting_for_truck/yc=jobs_waiting_for_YC)="
                f"{self.stats.resource_wait_minutes['qc']:.1f}/"
                f"{self.stats.resource_wait_minutes['truck']:.1f}/"
                f"{sum(self.stats.resource_wait_minutes[f'yc.{name}'] for name in self.cfg.yard.pools):.1f}; "
                f"mode={'concurrent' if self.cfg.policy.discharge_load_concurrency else 'discharge_then_load'}; "
                f"load_dispatch={self.cfg.policy.load_dispatch}; "
                f"truck_dispatch={self.cfg.policy.truck_dispatch}; "
                f"qc_assignment={self.cfg.policy.qc_assignment}; max_qcs_per_ship={self.cfg.qc.max_per_ship}; "
                f"speed_multiplier={self.cfg.trucks.speed_multiplier}."
            ),
        )
