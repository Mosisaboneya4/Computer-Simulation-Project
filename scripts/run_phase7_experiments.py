"""Phase 7 experiment runner.

Stochastic runs: 5-week simulation with a 1-week warm-up deleted, i.e. 4 measured
weeks. Common random numbers by replication (seed = master_seed + replication).

Design
------
The calibrated gap (1.9 min/move) carries the full 30-replication design.  A
smaller 10-replication check is run at gap 0 (mechanism-only) to show that the
policy conclusions do not depend on the calibration scalar.

Scenarios
---------
S1  baseline: 5 QCs, 25 trucks, quay-buffer load prefetch (push),
    discharge-priority truck dispatch, dynamic pooled QC assignment
S2  truck fleet sweep: 4, 8, 12, 16, 20, 22, 24, 25, 30, 40 (gap 1.9)
S3  crane assignment: reserve a dedicated pair of QCs per ship vs dynamic
S4  truck speed +10/+20/+30 % at the baseline fleet (25 trucks)
S5  integrated tandem dispatch (pull) vs independent dispatch (FIFO)
S6  truck-crane design grid (20/25/30 trucks x 4/6 QCs) and QC counts 3/7
Sensitivity: max QCs per ship 2, truck distance 2x/3x, exponential arrivals,
             peak-arrival stress.

Policy definitions (implemented in ``terminal.model``)
------------------------------------------------------
* ``truck_dispatch``: ``discharge_priority`` (baseline, blocked discharge QC
  served first), ``fifo`` (independent dispatch), ``load_priority`` (stress).
* ``qc_assignment``: ``dynamic`` (idle QCs may join a ship up to its cap) vs
  ``reserve_at_berth`` (the cap is reserved for the whole ship service).
* ``load_dispatch``: ``push`` (baseline quay-buffer prefetch) vs ``pull``
  (QC waits for the truck - integrated tandem handshake with blocking).

Usage
-----
    python scripts/run_phase7_experiments.py --quick
    python scripts/run_phase7_experiments.py --full --workers 2
    python scripts/run_phase7_experiments.py --full --workers 2 --resume
"""
from __future__ import annotations

import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from terminal.config import default_alexandria  # noqa: E402
from terminal.model import TerminalModel  # noqa: E402


MAIN_GAP = 1.9
CHECK_GAP = 0.0
GAPS = (CHECK_GAP, MAIN_GAP)
REPS_MAIN_DEFAULT = 30
REPS_CHECK_DEFAULT = 10
# The 2-core test machine makes a 37-point sweep x 2 gaps x 30 reps
# impractical.  The sweep keeps the region where the knee can occur
# (16-30 trucks) at single-truck resolution and samples the tails.
TRUCK_SWEEP_MAIN = (4, 8, 12, 16, 20, 22, 24, 25, 30, 40)
TRUCK_SWEEP_CORE = (4, 8, 12, 16, 20, 25, 30, 40)
TRUCK_SWEEP_CHECK = (4, 8, 12, 16, 20, 25, 30, 40)
TRUCK_SWEEP_QUICK = (4, 25, 40)
SPEED_MULTIPLIERS = (1.10, 1.20, 1.30)
DISTANCE_MULTIPLIERS = (1.0, 2.0, 3.0)
RUN_WEEKS = 5
WARMUP_WEEKS = 1
HORIZON_HOURS = RUN_WEEKS * 7 * 24
WARMUP_HOURS = WARMUP_WEEKS * 7 * 24

NUMERIC_COLUMNS = [
    "mean_ship_service_time_min",
    "median_ship_service_time_min",
    "p90_ship_service_time_min",
    "mean_ship_waiting_time_min",
    "throughput_teu_per_week",
    "throughput_containers_per_hour",
    "berth_occupancy",
    "qc_utilization",
    "yc_utilization_overall",
    "truck_utilization",
    "job_waiting_for_truck_min_total",
    "truck_waiting_for_yc_min_total",
    "qc_starvation_fraction",
    "qc_blocked_fraction",
    "mean_ship_queue_length",
    "max_ship_queue_length",
]


# ---------------------------------------------------------------------------
# configuration + worker
# ---------------------------------------------------------------------------

def apply_distance_multiplier(cfg, multiplier: float) -> None:
    cfg.trucks.distance_quay_import_m *= multiplier
    cfg.trucks.distance_quay_export_m *= multiplier
    cfg.trucks.distance_quay_other_m *= multiplier


def build_config(spec: dict):
    cfg = default_alexandria()
    cfg.arrival.mode = "stochastic"
    cfg.arrival.distribution = spec.get("distribution", "erlang")
    cfg.sim.horizon_hours = HORIZON_HOURS
    cfg.sim.warmup_hours = WARMUP_HOURS
    cfg.sim.scenario_name = spec["scenario"]
    cfg.qc.non_productive_gap_min = float(spec["gap"])

    if "erlang_scale_mult" in spec:
        cfg.arrival.erlang_scale_min *= float(spec["erlang_scale_mult"])
    if "trucks" in spec:
        cfg.trucks.count = int(spec["trucks"])
    if "speed_multiplier" in spec:
        cfg.trucks.speed_multiplier = float(spec["speed_multiplier"])
    if "distance_multiplier" in spec:
        apply_distance_multiplier(cfg, float(spec["distance_multiplier"]))
    if "max_qcs" in spec:
        cfg.qc.max_per_ship = int(spec["max_qcs"])
    if "qc_count" in spec:
        cfg.qc.count = int(spec["qc_count"])
    if "truck_dispatch" in spec:
        cfg.policy.truck_dispatch = spec["truck_dispatch"]
    if "qc_assignment" in spec:
        cfg.policy.qc_assignment = spec["qc_assignment"]
    if "load_dispatch" in spec:
        cfg.policy.load_dispatch = spec["load_dispatch"]
    return cfg


def run_replication(task: tuple[dict, int]) -> dict:
    """Run one replication. Top-level so it is picklable for multiprocessing."""
    spec, replication = task
    cfg = build_config(spec)
    kpi = TerminalModel(cfg, replication).run()
    row = kpi.to_dict()
    row["scenario"] = spec["scenario"]
    row["gap_setting"] = f"gap{float(spec['gap']):g}"
    row["implemented"] = int(spec.get("implemented", 1))
    return row


# ---------------------------------------------------------------------------
# scenario definitions
# ---------------------------------------------------------------------------

def gap_tag(gap: float) -> str:
    return f"gap{gap:g}"


def main_specs(gap: float = MAIN_GAP,
               truck_sweep=TRUCK_SWEEP_CORE,
               reps: int = REPS_MAIN_DEFAULT,
               extended: bool = False) -> list[dict]:
    """30-replication design at the calibrated gap.

    The default ('core') design is sized for a two-core machine: 21 scenarios,
    630 replications.  ``extended=True`` adds the intermediate speed points, the
    full truck-crane grid and the extra sensitivities / gap-0 check.
    """
    tag = gap_tag(gap)
    specs: list[dict] = []

    def add(scenario: str, **kwargs) -> None:
        specs.append({"scenario": f"{scenario}|{tag}", "gap": gap,
                      "replications": reps, **kwargs})

    add("S1_baseline")
    for trucks in truck_sweep:
        add(f"S2_trucks_{trucks}", trucks=trucks)

    # S3: dedicated pair per ship; dynamic pooling is the S1 baseline.
    add("S3_qc_assignment_reserved", qc_assignment="reserve_at_berth")

    # S4: truck speed at the baseline fleet.  The core design keeps only the
    # strongest (+30%) test; the extended design adds the dose-response.
    speeds = SPEED_MULTIPLIERS if extended else (1.30,)
    for speed in speeds:
        add(f"S4_speed_{speed:.2f}_baseline25", trucks=25,
            speed_multiplier=speed)

    # S5: integrated tandem handshake vs independent FIFO dispatch.
    add("S5_integrated_pull", load_dispatch="pull")
    add("S5_independent_fifo", truck_dispatch="fifo")

    # S6: truck-crane design grid (q=5 is covered by the S2 sweep) and the
    # extended crane-count curve.
    grid = ((20, 4), (20, 6), (25, 4), (25, 6), (30, 4), (30, 6)) \
        if extended else ((20, 6), (30, 4))
    for trucks, qcs in grid:
        add(f"S6_grid_t{trucks}_q{qcs}", trucks=trucks, qc_count=qcs)
    for qcs in (3, 7):
        add(f"S6_qcs_{qcs}", qc_count=qcs)

    # Sensitivities.
    add("Sensitivity_max_qcs_2", max_qcs=2)
    if extended:
        add("Sensitivity_distance_2x", distance_multiplier=2.0)
        add("Sensitivity_exponential_arrivals", distribution="exponential")
    add("Sensitivity_peak_arrival", erlang_scale_mult=0.7)

    # Demand-stress test of the two claims: at the baseline the terminal is
    # demand-limited, so throughput is nearly fixed by arrivals.  The peak
    # scenarios create a capacity-constrained regime where truck speed and
    # dispatch policy can actually move throughput.
    add("S7_peak_speed_1.30", erlang_scale_mult=0.7, speed_multiplier=1.30)
    add("S7_peak_pull", erlang_scale_mult=0.7, load_dispatch="pull")
    if extended:
        add("S7_peak_fifo", erlang_scale_mult=0.7, truck_dispatch="fifo")
    return specs


def check_specs(gap: float = CHECK_GAP,
                reps: int = REPS_CHECK_DEFAULT) -> list[dict]:
    """Smaller mechanism-only (gap 0) robustness check.

    Ten replications are enough to confirm the direction of the policy effects;
    the calibrated-gap design carries the 30-replication inferential weight.
    """
    tag = gap_tag(gap)
    specs: list[dict] = []

    def add(scenario: str, **kwargs) -> None:
        specs.append({"scenario": f"{scenario}|{tag}", "gap": gap,
                      "replications": reps, **kwargs})

    add("S1_baseline")
    for trucks in TRUCK_SWEEP_CHECK:
        add(f"S2_trucks_{trucks}", trucks=trucks)
    add("S3_qc_assignment_reserved", qc_assignment="reserve_at_berth")
    add("S5_integrated_pull", load_dispatch="pull")
    add("S5_independent_fifo", truck_dispatch="fifo")
    return specs


def quick_specs(reps: int = 3) -> list[dict]:
    """Small end-to-end smoke design (not for inference)."""
    specs: list[dict] = []
    for gap in GAPS:
        tag = gap_tag(gap)
        specs.append({"scenario": f"S1_baseline|{tag}", "gap": gap,
                      "replications": reps})
        for trucks in TRUCK_SWEEP_QUICK:
            specs.append({"scenario": f"S2_trucks_{trucks}|{tag}", "gap": gap,
                          "replications": reps, "trucks": trucks})
        specs.append({"scenario": f"S3_qc_assignment_reserved|{tag}", "gap": gap,
                      "replications": reps, "qc_assignment": "reserve_at_berth"})
        specs.append({"scenario": f"S4_speed_1.20_baseline25|{tag}", "gap": gap,
                      "replications": reps, "trucks": 25,
                      "speed_multiplier": 1.20})
        specs.append({"scenario": f"S5_integrated_pull|{tag}", "gap": gap,
                      "replications": reps, "load_dispatch": "pull"})
        specs.append({"scenario": f"S5_independent_fifo|{tag}", "gap": gap,
                      "replications": reps, "truck_dispatch": "fifo"})
        specs.append({"scenario": f"S6_qcs_3|{tag}", "gap": gap,
                      "replications": reps, "qc_count": 3})
        specs.append({"scenario": f"S6_qcs_7|{tag}", "gap": gap,
                      "replications": reps, "qc_count": 7})
        specs.append({"scenario": f"Sensitivity_peak_arrival|{tag}", "gap": gap,
                      "replications": reps, "erlang_scale_mult": 0.7})
    return specs


# ---------------------------------------------------------------------------
# execution / persistence
# ---------------------------------------------------------------------------

def run_tasks(tasks, workers: int, done, label: str, checkpoint_path: Path | None = None,
              checkpoint_every: int = 50) -> int:
    """Run tasks, skipping keys already in ``done``. Returns number newly run.

    When ``checkpoint_path`` is given the partial results are flushed every
    ``checkpoint_every`` completed replications, so an interrupted run can be
    continued with ``--resume`` without losing finished work.
    """
    pending = [
        t for t in tasks
        if (t[0]["scenario"], t[1]) not in done
    ]
    total = len(pending)
    if total == 0:
        print(f"[{label}] all {len(tasks)} replications already present; skipping.", flush=True)
        return 0
    print(f"[{label}] running {total} replication(s) with {workers} worker(s)...", flush=True)
    completed = 0

    def checkpoint() -> None:
        if checkpoint_path is not None and done:
            save_rows(checkpoint_path, done)
            print(f"  [{label}] checkpoint: {completed}/{total} new, "
                  f"{len(done)} rows on disk", flush=True)

    if workers <= 1:
        for task in pending:
            row = run_replication(task)
            done[(row["scenario"], row["replication"])] = row
            completed += 1
            if completed % checkpoint_every == 0:
                checkpoint()
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(run_replication, task) for task in pending]
            for future in as_completed(futures):
                row = future.result()
                done[(row["scenario"], row["replication"])] = row
                completed += 1
                if completed % checkpoint_every == 0:
                    checkpoint()
    print(f"[{label}] finished {completed} replication(s).", flush=True)
    return completed


def load_done(path: Path, resume: bool, valid_keys: set | None = None) -> dict:
    done: dict = {}
    if resume and path.exists():
        df = pd.read_csv(path)
        for row in df.to_dict("records"):
            key = (row["scenario"], int(row["replication"]))
            if valid_keys is None or key in valid_keys:
                done[key] = row
        print(f"[resume] loaded {len(done)} existing replication rows from {path.name}")
    return done


def save_rows(path: Path, done: dict) -> pd.DataFrame:
    df = pd.DataFrame(list(done.values()))
    df = df.sort_values(["scenario", "replication"]).reset_index(drop=True)
    safe_write_csv(df, path)
    return df


def safe_write_csv(df: pd.DataFrame, path: Path) -> Path:
    """Atomically write a CSV, falling back to ``<name>.new.csv`` if locked."""
    tmp = path.with_name(path.name + ".tmp")
    df.to_csv(tmp, index=False)
    try:
        os.replace(tmp, path)
        return path
    except PermissionError:
        alt = path.with_name(path.stem + ".new" + path.suffix)
        os.replace(tmp, alt)
        print(
            f"WARNING: {path.name} is locked by another application "
            f"(e.g. an open spreadsheet). Wrote {alt.name} instead. "
            "Close the file and rerun with --resume to refresh the canonical name.",
            flush=True,
        )
        return alt


def safe_write_text(text: str, path: Path) -> Path:
    try:
        path.write_text(text, encoding="utf-8")
        return path
    except PermissionError:
        alt = path.with_name(path.stem + ".new" + path.suffix)
        alt.write_text(text, encoding="utf-8")
        print(f"WARNING: {path.name} is locked; wrote {alt.name} instead.")
        return alt


def ci95(series: pd.Series) -> tuple[float, float, float]:
    import scipy.stats as stats

    arr = series.to_numpy(dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) < 2:
        mean = float(np.mean(arr)) if len(arr) else float("nan")
        return mean, mean, mean
    mean = float(np.mean(arr))
    sem = float(stats.sem(arr))
    if sem <= 0.0 or not np.isfinite(sem):
        return mean, mean, mean
    crit = float(stats.t.ppf(0.975, len(arr) - 1))
    half = crit * sem
    return mean, mean - half, mean + half


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for scenario, sub in df.groupby("scenario", sort=False):
        row = {
            "scenario": scenario,
            "gap_setting": sub["gap_setting"].iloc[0],
            "implemented": int(sub["implemented"].iloc[0]),
            "replications": int(len(sub)),
        }
        for column in NUMERIC_COLUMNS:
            mean, low, high = ci95(sub[column])
            row[f"{column}_mean"] = mean
            row[f"{column}_ci95_low"] = low
            row[f"{column}_ci95_high"] = high
        rows.append(row)
    return pd.DataFrame(rows)


def estimate_knee(summary: pd.DataFrame, gap: float, truck_sweep) -> int | None:
    """Smallest fleet whose mean service is within 2% of the best observed mean.

    A saturation rule is used instead of a step-to-step rule because the core
    sweep has uneven spacing (4, 8, 12, 16, 20, 25, 30, 40).  A step-to-step
    percentage would reward large steps and could place the knee at an arbitrary
    grid point.
    """
    tag = gap_tag(gap)
    frame = summary[
        summary["scenario"].str.startswith("S2_trucks_", na=False)
        & (summary["gap_setting"] == tag)
    ].copy()
    if frame.empty:
        return None
    frame["trucks"] = frame["scenario"].str.extract(r"S2_trucks_(\d+)").astype(int)
    frame = frame.sort_values("trucks")
    means = dict(zip(frame["trucks"].astype(int), frame["mean_ship_service_time_min_mean"]))
    trucks = sorted(means)
    if len(trucks) < 3:
        return None
    best = min(means.values())
    if best <= 0:
        return None
    for trucks_count in trucks:
        if means[trucks_count] <= best * 1.02:
            return int(trucks_count)
    return int(trucks[-1])


def write_plot(summary: pd.DataFrame, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(11, 6))
    for gap in GAPS:
        tag = gap_tag(gap)
        s2 = summary[
            summary["scenario"].str.startswith("S2_trucks_", na=False)
            & (summary["gap_setting"] == tag)
        ].copy()
        if s2.empty:
            continue
        s2["trucks"] = s2["scenario"].str.extract(r"S2_trucks_(\d+)").astype(int)
        s2 = s2.sort_values("trucks")
        ax.errorbar(
            s2["trucks"], s2["mean_ship_service_time_min_mean"],
            yerr=s2["mean_ship_service_time_min_mean"] - s2["mean_ship_service_time_min_ci95_low"],
            fmt="o-", label=f"S2 {tag}",
        )
    ax.set(title="S2 truck-fleet sweep: mean ship service time (95% CI)",
           xlabel="Truck fleet", ylabel="Mean ship service time (min)")
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def hypothesis_notes(summary: pd.DataFrame, knees: dict, suffix: str) -> str:
    lines = ["# Phase 7 quick auto-notes", ""] if suffix == "quick" else ["# Phase 7 full auto-notes", ""]

    baseline = summary[
        summary["scenario"].str.startswith("S1_baseline", na=False)
    ]
    for _, row in baseline.iterrows():
        lines.append(
            f"- Baseline {row['gap_setting']}: truck utilization "
            f"{row['truck_utilization_mean']:.3f}, mean service "
            f"{row['mean_ship_service_time_min_mean']:.1f} min."
        )

    lines.append("")
    lines.append("## S2 knee (within 2% of best observed mean service)")
    for gap in GAPS:
        knee = knees.get(gap)
        if knee is None:
            reason = ("not in submitted core design" if suffix == "full"
                      else "quick/preview run")
            lines.append(f"- gap{gap:g}: knee not established ({reason}).")
        else:
            lines.append(f"- gap{gap:g}: knee = {knee} trucks.")

    lines.append("")
    lines.append("## S4 speed effect relative to S1 baseline")
    for gap in GAPS:
        tag = gap_tag(gap)
        base = summary[
            summary["scenario"].str.startswith("S1_baseline", na=False)
            & (summary["gap_setting"] == tag)
        ]
        if base.empty:
            continue
        base_mean = float(base["mean_ship_service_time_min_mean"].iloc[0])
        for _, row in summary[summary["gap_setting"] == tag].iterrows():
            if not row["scenario"].startswith("S4_speed_"):
                continue
            change = (row["mean_ship_service_time_min_mean"] - base_mean) / base_mean * 100.0
            lines.append(
                f"- {row['scenario']}: {row['mean_ship_service_time_min_mean']:.1f} min "
                f"({change:+.2f}% vs baseline)."
            )

    lines.append("")
    lines.append("## Limitations / flags")
    lines.append("- Truck-fleet, speed and distance results depend on ASSUMED distances "
                 "(500/350/400 m) and BORROWED Taranto speeds.")
    lines.append("- Static crane assignment reserves a dedicated pair of QCs per ship; "
                 "other dedicated counts are a sensitivity, not a published ACT rule.")
    lines.append("- Warm-up is a fixed 1-week deletion plus exact window-based KPI "
                 "reconstruction, not a data-driven Welch truncation of the output series.")
    lines.append("- Costs are normalised units; only the truck:QC ratio is interpretable.")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true", help="3 replications, smoke design")
    parser.add_argument("--full", action="store_true",
                        help="30-replication experiment design")
    parser.add_argument("--extended", action="store_true",
                        help="larger design: full S2 sweep, dose-response, gap-0 check")
    parser.add_argument("--reps", type=int, default=REPS_MAIN_DEFAULT,
                        help="main-gap replications for --full (default 30)")
    parser.add_argument("--workers", type=int,
                        default=min(2, max(1, (os.cpu_count() or 2) - 0)))
    parser.add_argument("--resume", action="store_true", help="reuse existing per-replication rows")
    parser.add_argument("--knee-trucks", type=int, default=None,
                        help="override S2 knee (default: estimated from S2 sweep)")
    args = parser.parse_args()

    if not args.full and not args.quick:
        # default to quick so an accidental bare invocation is cheap
        args.quick = True

    suffix = "full" if args.full else "quick"
    if args.full:
        main_reps = max(2, int(args.reps))
        check_reps = max(2, main_reps // 3)
        truck_sweep = TRUCK_SWEEP_MAIN if args.extended else TRUCK_SWEEP_CORE
        specs = main_specs(MAIN_GAP, truck_sweep, main_reps,
                           extended=args.extended)
        if args.extended:
            specs += check_specs(CHECK_GAP, check_reps)
    else:
        main_reps = 3
        check_reps = 3
        specs = quick_specs(3)

    table_dir = ROOT / "reports" / "tables"
    figure_dir = ROOT / "reports" / "figures"
    table_dir.mkdir(parents=True, exist_ok=True)
    figure_dir.mkdir(parents=True, exist_ok=True)
    per_rep_path = table_dir / f"phase7_{suffix}_per_replication.csv"

    tasks = [(spec, rep) for spec in specs for rep in range(spec["replications"])]
    valid_keys = {(spec["scenario"], rep) for spec, rep in tasks}
    done = load_done(per_rep_path, args.resume, valid_keys=valid_keys)

    run_tasks(tasks, args.workers, done, "experiments", per_rep_path)
    df = save_rows(per_rep_path, done)
    summary = summarize(df)
    summary_path = safe_write_csv(summary, table_dir / f"phase7_{suffix}_kpi_summary.csv")

    # ---- knee per gap (S2 sweep) ----
    knees: dict[int, int | None] = {}
    for gap in GAPS:
        knee = estimate_knee(summary, gap, TRUCK_SWEEP_MAIN)
        if args.knee_trucks is not None:
            knee = int(args.knee_trucks)
        knees[gap] = knee
    print("S2 knees:", {gap_tag(g): knees[g] for g in GAPS})

    write_plot(summary, figure_dir / f"phase7_{suffix}_s2_service.png")

    knee_status = "ESTIMATED_FROM_FULL_RUN" if args.full else "QUICK_NOT_ESTABLISHED"
    knee_lines = [f"knee_status={knee_status}"]
    for gap in GAPS:
        value = str(knees[gap]) if knees[gap] is not None else "not_established"
        knee_lines.append(f"knee_trucks_gap{gap:g}={value}")
    knee_lines += [
        "method=smallest fleet whose mean service is within 2% of the best observed mean",
        f"design={'extended' if args.extended else ('core' if args.full else 'quick')}",
        f"main_replications_per_scenario={main_reps}; check_replications={check_reps}",
        f"run_weeks={RUN_WEEKS}; warmup_weeks={WARMUP_WEEKS}; measured_weeks={RUN_WEEKS - WARMUP_WEEKS}",
    ]
    knee_path = safe_write_text("\n".join(knee_lines) + "\n", table_dir / f"phase7_{suffix}_knee.txt")
    notes_path = safe_write_text(
        hypothesis_notes(summary, knees if args.full else {gap: None for gap in GAPS}, suffix),
        table_dir / f"phase7_{suffix}_notes.md",
    )

    with pd.option_context("display.max_columns", None, "display.width", 200):
        print(summary[
            ["scenario", "gap_setting", "implemented", "replications",
             "mean_ship_service_time_min_mean", "throughput_teu_per_week_mean",
             "berth_occupancy_mean", "qc_utilization_mean", "truck_utilization_mean"]
        ].to_string(index=False))
    print("Wrote", per_rep_path)
    print("Wrote", summary_path)
    print("Wrote", knee_path)
    print("Wrote", notes_path)


if __name__ == "__main__":
    main()
