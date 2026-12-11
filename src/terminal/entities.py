"""Domain entities for the simulation."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Optional


Direction = Literal["discharge", "load"]
PoolName = Literal["import", "export", "other"]


@dataclass
class ContainerJob:
    job_id: int
    ship_id: int
    direction: Direction
    pool: PoolName
    size_teu: int  # 1 or 2
    # timestamps
    created_min: float = 0.0
    qc_start_min: Optional[float] = None
    qc_end_min: Optional[float] = None
    truck_pickup_min: Optional[float] = None
    yard_start_min: Optional[float] = None
    yard_end_min: Optional[float] = None
    complete_min: Optional[float] = None


@dataclass
class Ship:
    ship_id: int
    arrival_min: float
    length_m: float
    total_teu: int
    discharge_teu: int
    load_teu: int
    discharge_containers: int
    load_containers: int
    # 20ft/40ft counts for move accounting
    discharge_20ft: int = 0
    discharge_40ft: int = 0
    load_20ft: int = 0
    load_40ft: int = 0
    # runtime
    berth_start_min: Optional[float] = None
    berth_end_min: Optional[float] = None
    assigned_berth: Optional[int] = None
    assigned_qcs: list[int] = field(default_factory=list)
    discharge_done: int = 0
    load_done: int = 0
    discharge_jobs: list[ContainerJob] = field(default_factory=list)
    load_jobs: list[ContainerJob] = field(default_factory=list)

    @property
    def total_containers(self) -> int:
        return self.discharge_containers + self.load_containers

    @property
    def all_done(self) -> bool:
        return self.discharge_done >= self.discharge_containers and self.load_done >= self.load_containers

    @property
    def operation_time_min(self) -> Optional[float]:
        if self.berth_start_min is None or self.berth_end_min is None:
            return None
        return self.berth_end_min - self.berth_start_min

    @property
    def waiting_time_min(self) -> Optional[float]:
        if self.berth_start_min is None:
            return None
        return self.berth_start_min - self.arrival_min
