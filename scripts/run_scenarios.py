"""Scenario runner for later Validation/Experiments phases.

The full S2 sweep is 4-40 trucks at 1x/2x/3x assumed truck distances. S4
crosses those distance multipliers with speed and baseline/S2-knee fleets.
Quick or non-30-rep runs are smoke checks only and do not determine a knee.
"""
from __future__ import annotations

import argparse
import sys
from copy import deepcopy
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from terminal.config import default_alexandria
from terminal.model import TerminalModel
from terminal.kpis import kpis_to_frame, summarize_kpis


DISTANCE_MULTIPLIERS = (1.0, 2.0, 3.0)
TRUCK_SWEEP = tuple(range(4, 41))
SPEED_MULTIPLIERS = (1.0, 1.2, 4.0 / 3.0)


def run_config(cfg, replications: int):
    rows = []
    for replication in range(replications):
        model = TerminalModel(deepcopy(cfg), replication)
        rows.append(model.run())
    return rows


def set_distance_multiplier(cfg, multiplier: float) -> None:
    cfg.trucks.distance_quay_import_m *= multiplier
    cfg.trucks.distance_quay_export_m *= multiplier
    cfg.trucks.distance_quay_other_m *= multiplier


def estimate_knee(rows: pd.DataFrame) -> int:
    ordered = rows.sort_values("trucks")
    means = dict(zip(ordered["trucks"], ordered["mean_ship_service_time_min_mean"]))
    trucks = list(means)
    for previous, current in zip(trucks, trucks[1:]):
        if means[previous] > 0:
            improvement = (means[previous] - means[current]) / means[previous]
            if improvement < 0.02:
                return int(current)
    return int(trucks[-1])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reps", type=int, default=30)
    parser.add_argument("--quick", action="store_true", help="small smoke run; does not determine the S2 knee")
    args = parser.parse_args()
    reps = 3 if args.quick else args.reps
    full_verification_reps = reps == 30 and not args.quick
    distance_multipliers = (1.0,) if args.quick else DISTANCE_MULTIPLIERS
    truck_values = (4, 25, 40) if args.quick else TRUCK_SWEEP

    out = ROOT / "reports" / "tables"
    out.mkdir(parents=True, exist_ok=True)
    all_rows = []

    cfg = default_alexandria()
    cfg.arrival.mode = "replay"
    cfg.sim.scenario_name = "S1_replay_baseline"
    all_rows += run_config(cfg, 1)

    cfg = default_alexandria()
    cfg.arrival.mode = "stochastic"
    cfg.sim.scenario_name = "S1_stochastic_baseline"
    cfg.sim.replications = reps
    all_rows += run_config(cfg, reps)

    s2_rows = []
    for distance_multiplier in distance_multipliers:
        for trucks in truck_values:
            cfg = default_alexandria()
            cfg.arrival.mode = "stochastic"
            cfg.trucks.count = trucks
            set_distance_multiplier(cfg, distance_multiplier)
            cfg.sim.scenario_name = f"S2_trucks_{trucks}_distx{distance_multiplier:g}"
            cfg.sim.replications = reps
            s2_rows += run_config(cfg, reps)

    all_rows += s2_rows
    df = kpis_to_frame(all_rows)
    df.to_csv(out / "scenario_replications.csv", index=False)
    summary = summarize_kpis(df, ["scenario"])
    summary.to_csv(out / "scenario_summary.csv", index=False)

    if not full_verification_reps:
        (out / "s2_knee.txt").write_text(
            f"knee_status=NOT_ESTABLISHED\nreplications_per_scenario={reps}\n"
            "note=Only a full 30-rep experiment run may establish the S2 knee.\n",
            encoding="utf-8",
        )
        print("Wrote smoke-run scenario tables to", out)
        print("S2 knee not established (requires full 30-rep run).")
        return

    knees = {}
    summary_s2 = summarize_kpis(kpis_to_frame(s2_rows), ["scenario"])
    for distance_multiplier in DISTANCE_MULTIPLIERS:
        mask = summary_s2["scenario"].str.endswith(f"distx{distance_multiplier:g}")
        distance_rows = summary_s2.loc[mask].copy()
        distance_rows["trucks"] = distance_rows["scenario"].str.extract(
            r"S2_trucks_(\d+)"
        ).astype(int)
        knees[distance_multiplier] = estimate_knee(distance_rows)

    s4_rows = []
    for distance_multiplier, knee in knees.items():
        for fleet_name, trucks in (("baseline25", 25), (f"knee{int(knee)}", int(knee))):
            for speed_multiplier in SPEED_MULTIPLIERS:
                cfg = default_alexandria()
                cfg.arrival.mode = "stochastic"
                cfg.trucks.count = trucks
                cfg.trucks.speed_multiplier = speed_multiplier
                set_distance_multiplier(cfg, distance_multiplier)
                cfg.sim.scenario_name = (
                    f"S4_speedx{speed_multiplier:.3f}_distx{distance_multiplier:g}_{fleet_name}"
                )
                cfg.sim.replications = reps
                s4_rows += run_config(cfg, reps)

    df2 = kpis_to_frame(s4_rows)
    df2.to_csv(out / "scenario_sensitivity_replications.csv", index=False)
    summarize_kpis(df2, ["scenario"]).to_csv(out / "scenario_sensitivity_summary.csv", index=False)
    knee_lines = ["knee_status=ESTABLISHED_FROM_FULL_30_REP_RUN"]
    knee_lines.extend(
        f"distance_multiplier={distance:g}x knee_trucks={trucks}"
        for distance, trucks in knees.items()
    )
    (out / "s2_knee.txt").write_text("\n".join(knee_lines) + "\n", encoding="utf-8")
    print("Wrote scenario tables to", out)
    print("S2 knees by assumed-distance multiplier:", knees)


if __name__ == "__main__":
    main()
