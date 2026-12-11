"""KPI collection and export."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd


@dataclass
class ReplicationKPIs:
    scenario: str
    replication: int
    seed: int
    horizon_min: float
    ships_served: int
    ships_arrived: int
    total_teu: float
    total_containers: float
    discharge_containers: float
    load_containers: float
    throughput_teu_per_week: float
    throughput_containers_per_hour: float
    mean_ship_service_time_min: float
    median_ship_service_time_min: float
    p90_ship_service_time_min: float
    mean_ship_waiting_time_min: float
    berth_occupancy: float
    qc_utilization: float
    yc_utilization_overall: float
    yc_utilization_import: float
    yc_utilization_export: float
    yc_utilization_other: float
    truck_utilization: float
    qc_blocked_time_min_total: float
    qc_blocked_fraction: float  # discharge no-truck: true QC-held minutes / (num_qcs*horizon)
    qc_assigned_time_min_total: float
    qc_assigned_wait_fraction: float
    qc_busy_min_total: float
    qc_idle_min_total: float
    qc_waiting_min_total: float
    truck_waiting_for_yc_min_total: float
    # Container-job minutes spent waiting to ACQUIRE a truck from the truck pool.
    # This is job-side truck acquisition wait; it is NOT truck time spent waiting for a QC
    # (see truck_waiting_for_yc_min_total for truck-side yard-crane wait).
    job_waiting_for_truck_min_total: float
    mean_ship_queue_length: float
    max_ship_queue_length: float
    qc_starvation_time_min_total: float = 0.0
    qc_starvation_fraction: float = 0.0  # bounded QC-held blocked time / QC-assigned time
    qc_starvation_diagnostic_min_total: float = 0.0  # legacy accumulated load-job wait; not a resource fraction
    qc_waiting_for_resource_min_total: float = 0.0  # queued QC demand, not occupied-QC time
    truck_busy_min_total: float = 0.0
    truck_blocked_min_total: float = 0.0
    truck_idle_min_total: float = 0.0
    truck_waiting_min_total: float = 0.0  # legacy duplicate of job_waiting_for_truck_min_total (job acquisition wait)
    yc_busy_min_total: float = 0.0
    yc_blocked_min_total: float = 0.0
    yc_idle_min_total: float = 0.0
    yc_waiting_min_total: float = 0.0
    # metadata
    notes: str = ""

    @property
    def qc_waiting_truck_fraction(self) -> float:
        # Backward-friendly alias: discharge blocking fraction (true QC-held no-truck minutes).
        return self.qc_blocked_fraction

    @property
    def truck_waiting_for_qc_min_total(self) -> float:
        """Deprecated alias kept for backward compatibility.

        Historically named ``truck_waiting_for_qc_min_total`` but the value is the time
        container jobs spent waiting to acquire a truck from the truck pool. It is not
        truck time waiting for a quay crane. Use ``job_waiting_for_truck_min_total``.
        """
        return self.job_waiting_for_truck_min_total

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def kpis_to_frame(rows: list[ReplicationKPIs]) -> pd.DataFrame:
    return pd.DataFrame([r.to_dict() for r in rows])


def summarize_kpis(df: pd.DataFrame, group_cols: list[str] | None = None) -> pd.DataFrame:
    if group_cols is None:
        group_cols = ["scenario"]
    numeric = df.select_dtypes(include="number").columns.difference(group_cols + ["replication", "seed"])
    agg = df.groupby(group_cols)[list(numeric)].agg(["mean", "std", "count"])
    # flatten
    agg.columns = ["_".join(c).strip("_") for c in agg.columns.to_flat_index()]
    agg = agg.reset_index()
    return agg
