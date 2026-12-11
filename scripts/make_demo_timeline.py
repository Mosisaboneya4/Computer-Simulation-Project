"""Generate the dashboard animation data from one replay run.

Outputs
-------
reports/tables/demo_timeline.csv : one snapshot every 30 simulated minutes
reports/tables/demo_ships.csv    : arrival / berth / departure per ship

The run uses the validated baseline (gap = 1.9 min/move) and a fixed seed, so
the dashboard always shows the same reproducible demonstration.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from terminal.config import default_alexandria  # noqa: E402
from terminal.model import TerminalModel  # noqa: E402


def main() -> None:
    cfg = default_alexandria()
    cfg.arrival.mode = "replay"
    cfg.qc.non_productive_gap_min = 1.9
    cfg.sim.timeline_interval_min = 30.0
    cfg.sim.scenario_name = "S1_baseline|gap1.9"

    model = TerminalModel(cfg, replication=0)
    kpi = model.run()

    table_dir = ROOT / "reports" / "tables"
    table_dir.mkdir(parents=True, exist_ok=True)
    timeline = pd.DataFrame(model.timeline)
    timeline.to_csv(table_dir / "demo_timeline.csv", index=False)

    ships = pd.DataFrame([
        {
            "ship_id": ship.ship_id,
            "arrival_hours": ship.arrival_min / 60.0,
            "berth_start_hours": (ship.berth_start_min or 0.0) / 60.0,
            "berth_end_hours": (ship.berth_end_min or 0.0) / 60.0,
            "teu": ship.total_teu,
            "containers": ship.total_containers,
            "assigned_qcs": len(ship.assigned_qcs),
            "service_min": ship.operation_time_min,
            "wait_min": ship.waiting_time_min,
        }
        for ship in model.ships
    ])
    ships.to_csv(table_dir / "demo_ships.csv", index=False)

    pd.DataFrame([{
        "mean_service_min": kpi.mean_ship_service_time_min,
        "throughput_teu_week": kpi.throughput_teu_per_week,
        "qc_utilization": kpi.qc_utilization,
        "truck_utilization": kpi.truck_utilization,
        "ships_served": kpi.ships_served,
    }]).to_csv(table_dir / "demo_baseline_kpis.csv", index=False)
    print(f"Wrote demo timeline ({len(timeline)} snapshots) and {len(ships)} ships.")


if __name__ == "__main__":
    main()
