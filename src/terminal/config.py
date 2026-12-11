"""Configuration for container terminal simulation.

All tunable parameters live here (no magic numbers in model logic).
Tags reflect data provenance: REAL / PUB-SIM / PUB-PARAM / DERIVED / ASSUMED / BORROWED / CALIBRATION.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Literal

import yaml


@dataclass
class YardPoolConfig:
    name: str
    servers: int
    tag: str
    note: str = ""


@dataclass
class TruckConfig:
    count: int = 25  # REAL
    payload_containers: int = 1  # REAL (tractor throughput 14421 == QC moves 14421)
    payload_teu: int = 2  # maximum payload used by the Taranto verification case
    speed_loaded_m_per_min: float = 300.0  # BORROWED Taranto
    speed_empty_m_per_min: float = 400.0  # BORROWED Taranto
    speed_multiplier: float = 1.0  # S4 scales travel component only
    fixed_handling_min_per_end: float = 0.5  # ASSUMED/CALIBRATION (hook-up/transfer; not travel)
    # Distances (meters) are ASSUMED placeholders; calibrated later.
    distance_quay_import_m: float = 500.0
    distance_quay_export_m: float = 350.0
    distance_quay_other_m: float = 400.0
    tag: str = "mixed:REAL+ASSUMED+BORROWED"


@dataclass
class QCConfig:
    count: int = 5  # REAL
    max_per_ship: int = 3  # parameter (default 3), D-010/D-020
    length_threshold_m: float = 60.0  # L_qc ASSUMED, sensitivity 40/80
    length_cap_enabled: bool = True
    stochastic_qc_per_ship: bool = False  # CALIBRATION variant: random 1/2/3-QC assignment
    qc_per_ship_probabilities: list[float] = field(default_factory=lambda: [1.0, 0.0, 0.0])
    # Static crane-assignment alternative: QCs reserved per ship for the whole
    # service.  Two is the common "dedicated pair" configuration.
    reserved_per_ship: int = 2
    # Service time model: CALIBRATION target 24-32 moves/h (PUB-SIM reference)
    mean_move_min: float = 1.7  # CALIBRATION: QC cycle per container move (excl. transfer handling)
    move_scatter_min: float = 0.4  # ASSUMED variability
    allow_join_later: bool = True
    non_productive_gap_min: float = 0.0  # CALIBRATION knob (default off). Use only if validation clearly fails; do not tune per-ship.
    tag: str = "mixed:REAL+ASSUMED+CALIBRATION"


@dataclass
class YardConfig:
    pools: dict[str, YardPoolConfig] = field(default_factory=lambda: {
        "import": YardPoolConfig("import", 6, "PUB-PARAM", "ALX-2 Table 3: 6 RTG import yards C1/C2/D1/D2/E1/E2"),
        "export": YardPoolConfig("export", 2, "PUB-PARAM", "ALX-2 Table 3: 2 RTG export yards B1/B2"),
        "other": YardPoolConfig("other", 8, "PARAM(default=REAL count)", "Default 8 empty-handler side spreaders; sensitivity 4/15"),
    })
    # Routing shares fallback (PUB-SIM-derived, ASSUMED) from ALX-2 Table 4
    import_share: float = 0.369  # 2046/5546
    export_share: float = 0.188  # 1040/5546
    empty_share: float = 0.279   # 1548/5546
    reefer_share: float = 0.098  # 543/5546
    hazardous_share: float = 0.067  # 369/5546
    yc_mean_move_min: float = 3.2  # CALIBRATION target 15-21 moves/h
    tag: str = "PUB-PARAM+ASSUMED"


@dataclass
class BerthConfig:
    count: int = 3  # PUB-PARAM (ALX-2 Fig.5)
    lengths_m: list[float] = field(default_factory=lambda: [125.0, 175.0, 225.0])  # derived from ranges
    allocation: Literal["fcfs"] = "fcfs"
    tag: str = "PUB-PARAM"


@dataclass
class ArrivalConfig:
    mode: Literal["replay", "stochastic"] = "replay"
    # stochastic interarrival (D-006)
    distribution: str = "erlang"
    erlang_k: int = 3
    erlang_scale_min: float = 282.27
    exponential_mean_min: float = 846.8
    tag: str = "REAL-fit (n=11, low power) / ASSUMED model"


@dataclass
class ShipSizeConfig:
    # D-007
    teu_min: int = 105
    teu_max: int = 1793
    teu_distribution: str = "weibull"  # best AIC by small margin; indicative
    # Discharge share sampled from empirical/bootstrap (12 ships)
    discharge_ratio_values: list[float] = field(default_factory=lambda: [
        0.719101, 0.642953, 0.746951, 0.311075, 0.453249, 0.670573,
        0.531792, 0.697417, 0.851034, 0.847619, 0.429895, 0.733408,
    ])
    # 20ft share of containers (empirical per ship) for 20/40 generation
    twenty_share_values: list[float] = field(default_factory=lambda: [
        0.301527, 0.251174, 0.456471, 0.340541, 0.445813, 0.393305,
        0.502165, 0.435787, 0.403084, 0.220339, 0.489739, 0.205205,
    ])
    teu_per_container_values: list[float] = field(default_factory=lambda: [
        1.698473, 1.748826, 1.543529, 1.659459, 1.554187, 1.606695,
        1.497835, 1.564214, 1.596916, 1.779661, 1.510261, 1.794795,
    ])
    mean_teu_per_container: float = 1.6222978723404256
    pct_20ft_containers: float = 0.37770212765957445
    tag: str = "REAL-derived (n=12, low power)"


@dataclass
class PolicyConfig:
    # Truck dispatch. ``discharge_priority`` is the original baseline: a truck
    # request created by a blocked discharge QC gets priority over a load fetch.
    # ``fifo`` is the independent-dispatch comparison; ``load_priority`` is a
    # stress case that favours the load side.
    truck_dispatch: Literal["discharge_priority", "fifo", "load_priority"] = "discharge_priority"
    # Crane assignment. ``dynamic`` lets idle QCs join a ship up to its cap.
    # ``reserve_at_berth`` assigns the cap at berthing and holds those QCs for
    # the whole ship service (no later joining), which is the static alternative.
    qc_assignment: Literal["dynamic", "reserve_at_berth"] = "dynamic"
    # Load-side dispatch. ``push`` is the validated baseline: export boxes are
    # fetched to a quay buffer ahead of the QC (independent dispatch).
    # ``pull`` is the integrated tandem-line alternative: a QC requests a truck
    # only when it is ready to load and blocks until the box arrives.
    load_dispatch: Literal["pull", "push"] = "push"
    discharge_load_concurrency: bool = True  # D-021 baseline
    qc_reassign_on_side_complete: bool = True
    tag: str = "ASSUMED baseline"


@dataclass
class CostConfig:
    # D-013 normalised cost units (per week). The absolute unit is arbitrary;
    # only the truck:QC ratio (1:3) is used for break-even statements.
    truck_cost_per_unit: float = 1.0
    crane_cost_per_unit: float = 3.0  # ASSUMED ratio; break-even analysis varies this
    yc_cost_per_unit: float = 1.5
    ship_wait_penalty_per_hour: float = 0.0
    # Validation SLA used for the cost-constrained recommendation.
    service_sla_min: float = 1040.7       # 1.10 x observed mean 946.08
    throughput_sla_teu_week: float = 8577.9  # 0.90 x observed 9531
    normalized: bool = True
    tag: str = "ASSUMED normalized"


@dataclass
class SimConfig:
    horizon_hours: float = 24 * 7 * 4  # 4 weeks
    warmup_hours: float = 0.0
    replications: int = 30
    master_seed: int = 20261208
    scenario_name: str = "S1_baseline"
    data_path: str = "data/raw/alexandria_ships_2014.csv"
    output_dir: str = "reports"
    # Demo/animation sampling. 0 disables it (no effect on experiments).
    timeline_interval_min: float = 0.0


@dataclass
class TerminalConfig:
    name: str = "alexandria"
    berths: BerthConfig = field(default_factory=BerthConfig)
    qc: QCConfig = field(default_factory=QCConfig)
    trucks: TruckConfig = field(default_factory=TruckConfig)
    yard: YardConfig = field(default_factory=YardConfig)
    arrival: ArrivalConfig = field(default_factory=ArrivalConfig)
    ship_size: ShipSizeConfig = field(default_factory=ShipSizeConfig)
    policy: PolicyConfig = field(default_factory=PolicyConfig)
    cost: CostConfig = field(default_factory=CostConfig)
    sim: SimConfig = field(default_factory=SimConfig)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_yaml(path: str | Path) -> "TerminalConfig":
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        return TerminalConfig.from_dict(data)

    @staticmethod
    def from_dict(data: dict[str, Any]) -> "TerminalConfig":
        cfg = TerminalConfig()
        for section in ["berths", "qc", "trucks", "yard", "arrival", "ship_size", "policy", "cost", "sim"]:
            if section in data:
                obj = getattr(cfg, section)
                for k, v in data[section].items():
                    if section == "yard" and k == "pools":
                        obj.pools = {pk: YardPoolConfig(**pv) for pk, pv in v.items()}
                    elif hasattr(obj, k):
                        setattr(obj, k, v)
        for k in ["name"]:
            if k in data:
                setattr(cfg, k, data[k])
        return cfg

    def dump_yaml(self, path: str | Path) -> None:
        Path(path).write_text(yaml.safe_dump(self.to_dict(), sort_keys=False), encoding="utf-8")


def default_alexandria() -> TerminalConfig:
    return TerminalConfig(name="alexandria")


def taranto_verification() -> TerminalConfig:
    cfg = TerminalConfig(name="taranto_verification")
    cfg.berths.count = 1
    cfg.berths.lengths_m = [500.0]
    cfg.qc.count = 4
    cfg.qc.max_per_ship = 4
    cfg.qc.length_cap_enabled = False
    cfg.qc.mean_move_min = 4.25  # PUB-PARAM expected QC cycle per 2-TEU trip
    cfg.qc.move_scatter_min = 0.0
    cfg.trucks.count = 20
    cfg.trucks.payload_teu = 2
    cfg.trucks.distance_quay_import_m = 500.0  # ASSUMED; Taranto distance not published
    cfg.trucks.distance_quay_export_m = 500.0
    cfg.trucks.distance_quay_other_m = 500.0
    cfg.trucks.speed_loaded_m_per_min = 300.0
    cfg.trucks.speed_empty_m_per_min = 400.0
    cfg.trucks.fixed_handling_min_per_end = 0.0
    # Only yc1..yc7 yard crane pools; no Alexandria import/export/other pools.
    # The Taranto code path (scripts/run_taranto.py) never routes to those pools.
    cfg.yard.pools = {
        f"yc{i}": YardPoolConfig(f"yc{i}", 1, "PUB-PARAM", f"Taranto yard crane YC{i}")
        for i in range(1, 8)
    }
    cfg.yard.yc_mean_move_min = 3.0  # PUB-PARAM expected YC cycle per 2-TEU trip
    cfg.arrival.mode = "replay"  # single-ship scenario handled by special case runner
    cfg.policy.discharge_load_concurrency = True
    cfg.sim.horizon_hours = 24
    return cfg
