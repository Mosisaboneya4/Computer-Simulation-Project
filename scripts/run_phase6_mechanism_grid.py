"""Gap-zero mechanism grid for Alexandria replay validation.

The grid varies maximum QCs per ship and length-based QC spacing. It uses
10 stochastic service-time seeds per configuration and never enables the gap
calibration knob.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from terminal.config import default_alexandria
from terminal.model import TerminalModel


SEEDS = 10
REAL_MEAN = 946.0833333333334
REAL_TRAIN_MEAN = 839.8333333333334
REAL_HOLDOUT_MEAN = 1052.3333333333333
REAL_BERTH_OCCUPANCY = 0.3169458403126745


def run_configuration(max_qcs: int, length_m: float,
                      stochastic: bool = False,
                      probabilities: list[float] | None = None):
    per_rep_ship = []
    replications = []
    for replication in range(SEEDS):
        cfg = default_alexandria()
        cfg.arrival.mode = "replay"
        cfg.qc.non_productive_gap_min = 0.0
        cfg.qc.max_per_ship = max_qcs
        cfg.qc.length_threshold_m = length_m
        cfg.qc.length_cap_enabled = True
        cfg.qc.stochastic_qc_per_ship = stochastic
        cfg.qc.qc_per_ship_probabilities = probabilities or [1.0, 0.0, 0.0]
        model = TerminalModel(copy.deepcopy(cfg), replication)
        kpi = model.run()
        net_moves = (
            kpi.total_containers / (kpi.qc_busy_min_total / 60.0)
            if kpi.qc_busy_min_total > 0
            else 0.0
        )
        replications.append({
            "max_qcs": max_qcs,
            "length_m": length_m,
            "stochastic": stochastic,
            "probabilities": "" if probabilities is None else ",".join(map(str, probabilities)),
            "replication": replication,
            "seed": kpi.seed,
            "mean_operation_min": kpi.mean_ship_service_time_min,
            "berth_occupancy": kpi.berth_occupancy,
            "qc_utilization": kpi.qc_utilization,
            "qc_net_moves_per_busy_hour": net_moves,
            "yc_utilization": kpi.yc_utilization_overall,
        })
        for ship in model.ships:
            if ship.operation_time_min is not None:
                per_rep_ship.append({
                    "max_qcs": max_qcs,
                    "length_m": length_m,
                    "stochastic": stochastic,
                    "probabilities": "" if probabilities is None else ",".join(map(str, probabilities)),
                    "replication": replication,
                    "ship_id": ship.ship_id,
                    "operation_time_min": float(ship.operation_time_min),
                })
    return pd.DataFrame(per_rep_ship), pd.DataFrame(replications)


def mean_ci(values: pd.Series) -> tuple[float, float, float]:
    arr = values.to_numpy(dtype=float)
    mean = float(np.mean(arr))
    if len(arr) < 2:
        return mean, mean, mean
    interval = stats.t.interval(0.95, len(arr) - 1, loc=mean, scale=stats.sem(arr))
    return mean, float(interval[0]), float(interval[1])


def main() -> None:
    table_dir = ROOT / "reports" / "tables"
    figure_dir = ROOT / "reports" / "figures"
    table_dir.mkdir(parents=True, exist_ok=True)
    figure_dir.mkdir(parents=True, exist_ok=True)

    real = pd.read_csv(ROOT / "data" / "raw" / "alexandria_ships_2014.csv")
    real_map = real.set_index("ship_id")["op_minutes_from_timestamps"].to_dict()

    rows = []
    all_ship_rows = []
    all_rep_rows = []
    for max_qcs in (1, 2, 3):
        for length_m in (60, 80, 100, 120):
            ships, reps = run_configuration(max_qcs, length_m)
            all_ship_rows.append(ships)
            all_rep_rows.append(reps)
            ship_means = ships.groupby("ship_id")["operation_time_min"].mean()
            train_mean = float(ship_means.loc[1:6].mean())
            holdout_mean = float(ship_means.loc[7:12].mean())
            train_error = (train_mean - REAL_TRAIN_MEAN) / REAL_TRAIN_MEAN * 100.0
            holdout_error = (holdout_mean - REAL_HOLDOUT_MEAN) / REAL_HOLDOUT_MEAN * 100.0
            mape = float(np.mean([
                abs(float(ship_means[ship_id]) - float(real_map[ship_id])) /
                float(real_map[ship_id]) * 100.0
                for ship_id in range(1, 13)
            ]))
            ks = stats.ks_2samp(
                real["op_minutes_from_timestamps"].to_numpy(),
                ship_means.to_numpy(),
            )
            mean_operation, low_operation, high_operation = mean_ci(
                reps["mean_operation_min"]
            )
            qc_utilization = float(reps["qc_utilization"].mean())
            qc_moves = float(reps["qc_net_moves_per_busy_hour"].mean())
            berth = float(reps["berth_occupancy"].mean())
            yc_utilization = float(reps["yc_utilization"].mean())
            rows.append({
                "max_qcs_per_ship": max_qcs,
                "length_threshold_m": length_m,
                "stochastic": False,
                "train_mean_min": train_mean,
                "train_error_pct": train_error,
                "holdout_mean_min": holdout_mean,
                "holdout_error_pct": holdout_error,
                "all_mean_min": mean_operation,
                "all_mean_ci95_low": low_operation,
                "all_mean_ci95_high": high_operation,
                "all_error_pct": (mean_operation - REAL_MEAN) / REAL_MEAN * 100.0,
                "mape_pct": mape,
                "ks_statistic": float(ks.statistic),
                "ks_pvalue": float(ks.pvalue),
                "qc_utilization": qc_utilization,
                "qc_net_moves_per_busy_hour": qc_moves,
                "yc_utilization": yc_utilization,
                "berth_occupancy": berth,
                "berth_error_pct": (berth - REAL_BERTH_OCCUPANCY) /
                                   REAL_BERTH_OCCUPANCY * 100.0,
            })

    # 31 containers/ship-hour / 27 moves/h = 1.148 implied average QCs/ship.
    # A simple two-point distribution 85.2% at 1 QC and 14.8% at 2 QCs
    # reproduces that average. This intentionally excludes 3-QC draws.
    probabilities = [0.852, 0.148, 0.0]
    ships, reps = run_configuration(
        max_qcs=3,
        length_m=60,
        stochastic=True,
        probabilities=probabilities,
    )
    all_ship_rows.append(ships)
    all_rep_rows.append(reps)
    ship_means = ships.groupby("ship_id")["operation_time_min"].mean()
    train_mean = float(ship_means.loc[1:6].mean())
    holdout_mean = float(ship_means.loc[7:12].mean())
    mape = float(np.mean([
        abs(float(ship_means[ship_id]) - float(real_map[ship_id])) /
        float(real_map[ship_id]) * 100.0
        for ship_id in range(1, 13)
    ]))
    ks = stats.ks_2samp(real["op_minutes_from_timestamps"].to_numpy(),
                        ship_means.to_numpy())
    mean_operation, low_operation, high_operation = mean_ci(reps["mean_operation_min"])
    rows.append({
        "max_qcs_per_ship": 3,
        "length_threshold_m": 60,
        "stochastic": True,
        "probabilities": probabilities,
        "train_mean_min": train_mean,
        "train_error_pct": (train_mean - REAL_TRAIN_MEAN) / REAL_TRAIN_MEAN * 100.0,
        "holdout_mean_min": holdout_mean,
        "holdout_error_pct": (holdout_mean - REAL_HOLDOUT_MEAN) /
                             REAL_HOLDOUT_MEAN * 100.0,
        "all_mean_min": mean_operation,
        "all_mean_ci95_low": low_operation,
        "all_mean_ci95_high": high_operation,
        "all_error_pct": (mean_operation - REAL_MEAN) / REAL_MEAN * 100.0,
        "mape_pct": mape,
        "ks_statistic": float(ks.statistic),
        "ks_pvalue": float(ks.pvalue),
        "qc_utilization": float(reps["qc_utilization"].mean()),
        "qc_net_moves_per_busy_hour": float(reps["qc_net_moves_per_busy_hour"].mean()),
        "yc_utilization": float(reps["yc_utilization"].mean()),
        "berth_occupancy": float(reps["berth_occupancy"].mean()),
        "berth_error_pct": (float(reps["berth_occupancy"].mean()) - REAL_BERTH_OCCUPANCY) /
                           REAL_BERTH_OCCUPANCY * 100.0,
    })

    grid = pd.DataFrame(rows)
    grid.to_csv(table_dir / "phase6_gap0_mechanism_grid.csv", index=False)
    fixed = grid[~grid["stochastic"].fillna(False)].copy()
    chosen = fixed.loc[
        (fixed["train_error_pct"].abs()).idxmin()
    ].copy()
    selected_max = int(chosen["max_qcs_per_ship"])
    selected_length = float(chosen["length_threshold_m"])

    ship_frame = pd.concat(all_ship_rows, ignore_index=True)
    rep_frame = pd.concat(all_rep_rows, ignore_index=True)
    ship_frame.to_csv(table_dir / "phase6_gap0_per_rep_ship.csv", index=False)
    rep_frame.to_csv(table_dir / "phase6_gap0_replications.csv", index=False)

    selected_ships = ship_frame[
        (ship_frame["stochastic"] == False) &
        (ship_frame["max_qcs"].astype(int) == selected_max) &
        (np.isclose(ship_frame["length_m"].astype(float), selected_length))
    ]
    selected_means = selected_ships.groupby("ship_id")["operation_time_min"].mean()
    per_ship = []
    for ship_id in range(1, 13):
        vals = selected_ships[
            selected_ships["ship_id"] == ship_id
        ]["operation_time_min"]
        mean, low, high = mean_ci(vals)
        real_value = float(real_map[ship_id])
        per_ship.append({
            "ship_id": ship_id,
            "real_min": real_value,
            "sim_mean_min": mean,
            "ci95_low_min": low,
            "ci95_high_min": high,
            "error_pct": (mean - real_value) / real_value * 100.0,
        })
    pd.DataFrame(per_ship).to_csv(
        table_dir / "phase6_gap0_selected_per_ship.csv",
        index=False,
    )

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.scatter(range(1, 13),
               [real_map[i] for i in range(1, 13)],
               color="#111827", label="REAL", zorder=3)
    ax.errorbar(range(1, 13),
                [selected_means[i] for i in range(1, 13)],
                yerr=[0.0] * 12,
                fmt="o-", color="#5b4b8a",
                label=f"gap 0 mechanism max={selected_max}, L={selected_length:g}")
    ax.set(title="Gap-zero mechanism validation: per-ship operation time",
           xlabel="Ship ID", ylabel="Operation time (min)")
    ax.set_xticks(range(1, 13))
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(figure_dir / "validation_gap0_mechanism_per_ship.png", dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 6))
    real_times = np.sort(real["op_minutes_from_timestamps"].to_numpy())
    ax.plot(real_times,
            np.arange(1, len(real_times)+1)/len(real_times),
            drawstyle="steps-post", label="REAL", color="#111827", linewidth=2)
    sim_values = np.sort(selected_means.to_numpy())
    ax.plot(sim_values,
            np.arange(1, len(sim_values)+1)/len(sim_values),
            drawstyle="steps-post", label="Selected gap-zero mechanism",
            color="#5b4b8a", linewidth=2)
    ax.set(title="Gap-zero mechanism ECDF (n=12)", xlabel="Operation time (min)",
           ylabel="ECDF")
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(figure_dir / "validation_gap0_mechanism_ecdf.png", dpi=160)
    plt.close(fig)

    print(grid.to_string(index=False))
    print("\nSelected fixed mechanism:",
          "max_qcs=", selected_max,
          "length_threshold_m=", selected_length)


if __name__ == "__main__":
    main()
