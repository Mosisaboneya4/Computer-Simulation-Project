"""Phase 6 validation for the Alexandria replay using real ship data.

Runs 30 stochastic service-time seeds for replay ships. It reports uncalibrated
and calibrated validation separately and never changes the model default gap.
"""
from __future__ import annotations

import copy
import math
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


REPlications = 30
CALIBRATED_GAP_MIN = 1.9
REAL_THROUGHPUT_TEU_WEEK = 9531.0


def mean_ci(values: list[float]) -> tuple[float, float, float]:
    arr = np.asarray(values, dtype=float)
    mean = float(np.mean(arr))
    if len(arr) < 2:
        return mean, mean, mean
    sem = stats.sem(arr)
    low, high = stats.t.interval(0.95, len(arr) - 1, loc=mean, scale=sem)
    return mean, float(low), float(high)


def run_gap(gap: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    per_ship_rows = []
    replication_rows = []
    for replication in range(REPlications):
        cfg = default_alexandria()
        cfg.arrival.mode = "replay"
        cfg.qc.non_productive_gap_min = gap
        model = TerminalModel(copy.deepcopy(cfg), replication)
        kpi = model.run()
        net_moves_per_busy_qc_hour = (
            kpi.total_containers / (kpi.qc_busy_min_total / 60.0)
            if kpi.qc_busy_min_total > 0
            else 0.0
        )
        replication_rows.append({
            "gap": gap,
            "replication": replication,
            "seed": kpi.seed,
            "mean_operation_min": kpi.mean_ship_service_time_min,
            "throughput_teu_per_week": kpi.throughput_teu_per_week,
            "berth_occupancy": kpi.berth_occupancy,
            "qc_utilization": kpi.qc_utilization,
            "yc_utilization": kpi.yc_utilization_overall,
            "truck_utilization": kpi.truck_utilization,
            "qc_net_moves_per_busy_hour": net_moves_per_busy_qc_hour,
        })
        for ship in model.ships:
            if ship.operation_time_min is not None:
                per_ship_rows.append({
                    "gap": gap,
                    "replication": replication,
                    "seed": kpi.seed,
                    "ship_id": ship.ship_id,
                    "operation_time_min": float(ship.operation_time_min),
                })
    return pd.DataFrame(per_ship_rows), pd.DataFrame(replication_rows)


def make_plots(real: pd.DataFrame, sim_by_gap: dict[float, pd.DataFrame],
               rep_by_gap: dict[float, pd.DataFrame], out: Path) -> None:
    fig_dir = out / "reports" / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    real_map = real.set_index("ship_id")["op_minutes_from_timestamps"].to_dict()
    colors = {0.0: "#b23a48", CALIBRATED_GAP_MIN: "#5b4b8a"}

    fig, ax = plt.subplots(figsize=(10, 6))
    ship_ids = list(real["ship_id"])
    ax.scatter(ship_ids, [real_map[s] for s in ship_ids], marker="o", s=65,
               label="REAL", color="#111827", zorder=3)
    for gap, sim in sim_by_gap.items():
        means = sim.groupby("ship_id")["operation_time_min"].mean()
        ci = sim.groupby("ship_id")["operation_time_min"].apply(
            lambda x: stats.t.interval(0.95, len(x)-1, loc=np.mean(x),
                                       scale=stats.sem(x))[1] - np.mean(x)
            if len(x) > 1 else 0.0
        )
        label = "UNCALIBRATED gap 0" if gap == 0.0 else "CALIBRATED gap 1.9"
        ax.errorbar(ship_ids, [means[s] for s in ship_ids],
                    yerr=[ci[s] for s in ship_ids], fmt="o-", capsize=3,
                    label=label, color=colors[gap], alpha=0.9)
    ax.set(title="Alexandria real vs simulated operation time",
           xlabel="Ship ID", ylabel="Operation time (min)")
    ax.set_xticks(ship_ids)
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(fig_dir / "validation_per_ship.png", dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 6))
    real_times = np.sort(real["op_minutes_from_timestamps"].to_numpy())
    real_ecdf = np.arange(1, len(real_times)+1) / len(real_times)
    ax.plot(real_times, real_ecdf, drawstyle="steps-post", label="REAL",
            color="#111827", linewidth=2)
    for gap, sim in sim_by_gap.items():
        means = sim.groupby("ship_id")["operation_time_min"].mean()
        vals = np.sort(means.to_numpy())
        ecdf = np.arange(1, len(vals)+1) / len(vals)
        label = "UNCALIBRATED" if gap == 0.0 else "CALIBRATED"
        ax.plot(vals, ecdf, drawstyle="steps-post", label=label,
                color=colors[gap], linewidth=2)
    ax.set(title="Operation-time ECDF (n=12 ships)",
           xlabel="Operation time (min)", ylabel="ECDF")
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(fig_dir / "validation_ecdf.png", dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    labels = ["UNCALIBRATED", "CALIBRATED"]
    throughput_means = [rep_by_gap[g]["throughput_teu_per_week"].mean()
                        for g in (0.0, CALIBRATED_GAP_MIN)]
    ax.bar(labels, throughput_means, color=[colors[0.0], colors[CALIBRATED_GAP_MIN]])
    ax.axhline(REAL_THROUGHPUT_TEU_WEEK, color="#111827", linestyle="--",
               label="REAL 9,531 TEU/week")
    ax.set(title="Replay throughput", ylabel="TEU/week")
    ax.grid(axis="y", alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(fig_dir / "validation_throughput.png", dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    real_berth = real_berth_occupancy(real)
    berth_means = [rep_by_gap[g]["berth_occupancy"].mean()
                   for g in (0.0, CALIBRATED_GAP_MIN)]
    ax.bar(["REAL", "UNCALIBRATED", "CALIBRATED"],
           [real_berth, berth_means[0], berth_means[1]],
           color=["#111827", colors[0.0], colors[CALIBRATED_GAP_MIN]])
    ax.set(title="Berth occupancy proxy", ylabel="Fraction")
    ax.set_ylim(0, 1)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(fig_dir / "validation_berth_occupancy.png", dpi=160)
    plt.close(fig)


def real_berth_occupancy(real: pd.DataFrame) -> float:
    starts = pd.to_datetime(real["op_start"], errors="raise")
    ends = pd.to_datetime(real["op_end"], errors="raise")
    horizon = float((ends.max() - starts.min()).total_seconds() / 60.0)
    # Conservative timestamp proxy: sum observed operation intervals divided
    # by three berths and the full observed horizon.
    busy = float(((ends - starts).dt.total_seconds() / 60.0).sum())
    return busy / (3.0 * horizon)


def calibration_30_seed_report() -> tuple[float, pd.DataFrame]:
    real = pd.read_csv(ROOT / "data" / "raw" / "alexandria_ships_2014.csv")
    real_train = real[real["ship_id"] <= 6]["op_minutes_from_timestamps"].mean()
    real_hold = real[real["ship_id"] >= 7]["op_minutes_from_timestamps"].mean()
    real_all = real["op_minutes_from_timestamps"].mean()

    candidate_gaps = [0.0, 1.0, 1.5, 1.8, 1.9, 2.0, 2.5, 3.0]
    rows = []
    for gap in candidate_gaps:
        per_ship, reps = run_gap(gap)
        train_means = per_ship[per_ship["ship_id"] <= 6].groupby("replication")[
            "operation_time_min"
        ].mean()
        hold_means = per_ship[per_ship["ship_id"] >= 7].groupby("replication")[
            "operation_time_min"
        ].mean()
        all_means = per_ship.groupby("replication")["operation_time_min"].mean()
        train_error = train_means.to_numpy() - real_train
        hold_error = hold_means.to_numpy() - real_hold
        all_error = all_means.to_numpy() - real_all
        rows.append({
            "gap": gap,
            "train_mean": float(train_means.mean()),
            "train_error_pct": float(np.mean(train_error) / real_train * 100.0),
            "train_mean_sd": float(train_means.std(ddof=1)),
            "hold_mean": float(hold_means.mean()),
            "hold_error_pct": float(np.mean(hold_error) / real_hold * 100.0),
            "hold_mean_sd": float(hold_means.std(ddof=1)),
            "all_mean": float(all_means.mean()),
            "all_error_pct": float(np.mean(all_error) / real_all * 100.0),
            "all_mean_sd": float(all_means.std(ddof=1)),
        })
    return CALIBRATED_GAP_MIN, pd.DataFrame(rows)


def split_cross_validation(real: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    train7_hold6 = []
    loo_rows = []
    loo_fit_rows = []
    candidate_gaps = [0.0, 1.0, 1.5, 1.8, 1.9, 2.0, 2.5, 3.0]
    real_map = real.set_index("ship_id")["op_minutes_from_timestamps"].to_dict()

    # Leave-one-out seed-0 fit: select a mean-error gap from the 11 training
    # ships, then report that excluded ship's error. This is supplementary
    # evidence only; the primary gap uses 30 seeds on the fixed split.
    for excluded in range(1, 13):
        training_ids = [i for i in range(1, 13) if i != excluded]
        fitted = []
        for gap in candidate_gaps:
            cfg = default_alexandria()
            cfg.arrival.mode = "replay"
            cfg.qc.non_productive_gap_min = gap
            model = TerminalModel(copy.deepcopy(cfg), 0)
            model.run()
            vals = {int(s.ship_id): float(s.operation_time_min) for s in model.ships
                    if s.operation_time_min is not None}
            mae = float(np.mean([
                abs(vals[i] - float(real_map[i])) / float(real_map[i]) * 100.0
                for i in training_ids
            ]))
            fitted.append((mae, gap))
        _, gap_fit = min(fitted)

        cfg = default_alexandria()
        cfg.arrival.mode = "replay"
        cfg.qc.non_productive_gap_min = gap_fit
        model = TerminalModel(copy.deepcopy(cfg), 0)
        model.run()
        vals = {int(s.ship_id): float(s.operation_time_min) for s in model.ships
                if s.operation_time_min is not None}
        real_value = float(real_map[excluded])
        sim_value = vals[excluded]
        loo_fit_rows.append({
            "excluded_ship_id": excluded,
            "loo_seed0_fitted_gap": gap_fit,
            "train_mape_pct": min(fitted)[0],
            "real_min": real_value,
            "sim_min": sim_value,
            "error_pct": (sim_value - real_value) / real_value * 100.0,
        })

    # Fixed 1.9-min gap calibration; 30 replay seeds in both directions.
    for replication in range(REPlications):
        cfg = default_alexandria()
        cfg.arrival.mode = "replay"
        cfg.qc.non_productive_gap_min = CALIBRATED_GAP_MIN
        model = TerminalModel(copy.deepcopy(cfg), replication)
        model.run()
        vals = {int(s.ship_id): float(s.operation_time_min) for s in model.ships
                if s.operation_time_min is not None}
        train7_hold6.append({
            "replication": replication,
            "train7_mean": float(np.mean([vals[i] for i in range(7, 13)])),
            "test1_mean": float(np.mean([vals[i] for i in range(1, 7)])),
        })
        for ship_id, sim in vals.items():
            loo_rows.append({
                "ship_id": ship_id,
                "replication": replication,
                "real": float(real_map[ship_id]),
                "sim": sim,
                "error_pct": (sim - float(real_map[ship_id])) /
                             float(real_map[ship_id]) * 100.0,
            })
    return pd.DataFrame(train7_hold6), pd.DataFrame(loo_rows), pd.DataFrame(loo_fit_rows)


def main() -> None:
    table_dir = ROOT / "reports" / "tables"
    table_dir.mkdir(parents=True, exist_ok=True)

    real = pd.read_csv(ROOT / "data" / "raw" / "alexandria_ships_2014.csv")

    chosen_gap, calibration = calibration_30_seed_report()
    calibration.to_csv(table_dir / "phase6_calibration_30_seed.csv", index=False)

    sim_by_gap = {}
    rep_by_gap = {}
    for gap in (0.0, chosen_gap):
        sim, rep = run_gap(gap)
        sim_by_gap[gap] = sim
        rep_by_gap[gap] = rep

    sim_by_gap[0.0].to_csv(table_dir / "phase6_uncalibrated_per_rep_ship.csv", index=False)
    sim_by_gap[chosen_gap].to_csv(table_dir / "phase6_calibrated_per_rep_ship.csv", index=False)
    rep_by_gap[0.0].to_csv(table_dir / "phase6_uncalibrated_replications.csv", index=False)
    rep_by_gap[chosen_gap].to_csv(table_dir / "phase6_calibrated_replications.csv", index=False)

    reverse, loo, loo_fit = split_cross_validation(real)
    reverse.to_csv(table_dir / "phase6_reverse_split_30_seed.csv", index=False)
    loo.to_csv(table_dir / "phase6_leave_one_out_fixed_gap.csv", index=False)
    loo_fit.to_csv(table_dir / "phase6_leave_one_out_seed0_gap_fit.csv", index=False)

    make_plots(real, sim_by_gap, rep_by_gap, ROOT)

    real_map = real.set_index("ship_id")["op_minutes_from_timestamps"].to_dict()
    comparison_rows = []
    for gap in (0.0, chosen_gap):
        sim = sim_by_gap[gap]
        for ship_id in sorted(real["ship_id"]):
            vals = sim[sim["ship_id"] == ship_id]["operation_time_min"].tolist()
            mean, low, high = mean_ci(vals)
            real_value = float(real_map[ship_id])
            comparison_rows.append({
                "gap": gap,
                "ship_id": ship_id,
                "real_min": real_value,
                "sim_mean_min": mean,
                "ci95_low_min": low,
                "ci95_high_min": high,
                "error_pct": (mean - real_value) / real_value * 100.0,
            })
    comparison = pd.DataFrame(comparison_rows)
    comparison.to_csv(table_dir / "phase6_per_ship_comparison.csv", index=False)

    summary_rows = []
    for gap in (0.0, chosen_gap):
        rep = rep_by_gap[gap]
        sim = sim_by_gap[gap]
        real_mean = float(real["op_minutes_from_timestamps"].mean())
        sim_ship_means = sim.groupby("ship_id")["operation_time_min"].mean()
        pair_real = real.set_index("ship_id").loc[sim_ship_means.index,
                                                   "op_minutes_from_timestamps"].to_numpy()
        pair_sim = sim_ship_means.to_numpy()
        t_result = stats.ttest_rel(pair_real, pair_sim)
        mape = float(np.mean(np.abs((pair_sim - pair_real) / pair_real)) * 100.0)
        ks = stats.ks_2samp(pair_real, pair_sim)
        mean_throughput = float(rep["throughput_teu_per_week"].mean())
        mean_throughput_ci = mean_ci(rep["throughput_teu_per_week"].tolist())
        mean_berth = float(rep["berth_occupancy"].mean())
        qc_util = float(rep["qc_utilization"].mean())
        yc_util = float(rep["yc_utilization"].mean())
        truck_util = float(rep["truck_utilization"].mean())
        qc_moves = float(rep["qc_net_moves_per_busy_hour"].mean())
        mean_operation = float(pair_sim.mean())
        mean_error_pct = (mean_operation - real_mean) / real_mean * 100.0
        throughput_error_pct = (mean_throughput - REAL_THROUGHPUT_TEU_WEEK) / REAL_THROUGHPUT_TEU_WEEK * 100.0
        summary_rows.append({
            "gap": gap,
            "n_ships": 12,
            "n_replications": REPlications,
            "real_mean_operation_min": real_mean,
            "sim_mean_operation_min": mean_operation,
            "mean_operation_error_pct": mean_error_pct,
            "mape_pct": mape,
            "paired_t_pvalue": float(t_result.pvalue),
            "paired_t_statistic": float(t_result.statistic),
            "ks_statistic": float(ks.statistic),
            "ks_pvalue": float(ks.pvalue),
            "real_throughput_teu_per_week": REAL_THROUGHPUT_TEU_WEEK,
            "sim_throughput_mean_teu_per_week": mean_throughput,
            "sim_throughput_ci95_low": mean_throughput_ci[1],
            "sim_throughput_ci95_high": mean_throughput_ci[2],
            "throughput_error_pct": throughput_error_pct,
            "real_berth_occupancy": real_berth_occupancy(real),
            "sim_berth_occupancy": mean_berth,
            "qc_utilization": qc_util,
            "yc_utilization": yc_util,
            "truck_utilization": truck_util,
            "qc_net_moves_per_busy_hour": qc_moves,
            "pub_sim_qc_moves_h_min": 24.0,
            "pub_sim_qc_moves_h_max": 32.0,
            "pub_sim_qc_working_pct_min": 38.0,
            "pub_sim_qc_working_pct_max": 41.0,
        })
    summary = pd.DataFrame(summary_rows)
    summary.to_csv(table_dir / "phase6_summary.csv", index=False)

    print(calibration.to_string(index=False))
    print("\n", summary.to_string(index=False))
    print("\nPer-ship comparison:")
    print(comparison.to_string(index=False))


if __name__ == "__main__":
    main()
