"""Render reports/phase7_experiments.md from the Phase 7 per-replication CSV.

The report is generated (not hand-edited) so every number is traceable to
reports/tables/phase7_<suffix>_per_replication.csv.

Usage:
    python scripts/write_phase7_report.py --suffix full
    python scripts/write_phase7_report.py --suffix quick
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import scipy.stats as stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

GAPS = (0.0, 1.9)

# Published / observed 2014 Alexandria reference values used in Phase 6.
REAL_MEAN_SERVICE_MIN = 946.08
REAL_THROUGHPUT_TEU_WEEK = 9531.0
REAL_BERTH_OCCUPANCY = 0.3169
PUB_QC_UTIL_RANGE = (0.38, 0.41)
PUB_QC_NET_MOVES_RANGE = (24.0, 32.0)


def mean_ci(series: pd.Series) -> tuple[float, float, float, int]:
    arr = series.to_numpy(dtype=float)
    arr = arr[np.isfinite(arr)]
    n = len(arr)
    mean = float(np.mean(arr)) if n else float("nan")
    if n < 2:
        return mean, mean, mean, n
    half = float(stats.t.ppf(0.975, n - 1) * stats.sem(arr))
    return mean, mean - half, mean + half, n


def baseline_stats(df: pd.DataFrame, gap: float) -> dict:
    tag = f"gap{gap:g}"
    sub = df[(df["scenario"] == f"S1_baseline|{tag}")]
    out = {}
    for column in (
        "mean_ship_service_time_min",
        "throughput_teu_per_week",
        "berth_occupancy",
        "qc_utilization",
        "truck_utilization",
        "qc_starvation_fraction",
        "job_waiting_for_truck_min_total",
        "truck_waiting_for_yc_min_total",
    ):
        mean, low, high, n = mean_ci(sub[column])
        out[column] = (mean, low, high, n)
    return out


def s2_rows(df: pd.DataFrame, gap: float, sweep=range(4, 41)) -> pd.DataFrame:
    tag = f"gap{gap:g}"
    rows = []
    for trucks in sweep:
        sub = df[df["scenario"] == f"S2_trucks_{trucks}|{tag}"]
        if sub.empty:
            continue
        mean, low, high, n = mean_ci(sub["mean_ship_service_time_min"])
        rows.append({"trucks": trucks, "mean": mean, "low": low, "high": high, "n": n})
    return pd.DataFrame(rows)


def knee(frame: pd.DataFrame, threshold: float = 0.02) -> int | None:
    if len(frame) < 8:
        return None
    frame = frame.sort_values("trucks").reset_index(drop=True)
    for i in range(1, len(frame)):
        prev = frame.loc[i - 1, "mean"]
        cur = frame.loc[i, "mean"]
        if prev > 0 and (prev - cur) / prev < threshold:
            return int(frame.loc[i, "trucks"])
    return int(frame["trucks"].iloc[-1])


def scenario_row(df: pd.DataFrame, scenario: str, gap: float) -> dict | None:
    tag = f"gap{gap:g}"
    sub = df[(df["scenario"] == f"{scenario}|{tag}")]
    if sub.empty:
        return None
    mean, low, high, n = mean_ci(sub["mean_ship_service_time_min"])
    thr, thr_low, thr_high, _ = mean_ci(sub["throughput_teu_per_week"])
    return {
        "scenario": scenario,
        "n": n,
        "service": mean,
        "low": low,
        "high": high,
        "throughput": thr,
        "truck_util": float(sub["truck_utilization"].mean()),
        "qc_util": float(sub["qc_utilization"].mean()),
        "implemented": int(sub["implemented"].iloc[0]),
    }


def fmt_row(row: dict, base_service: float | None = None) -> str:
    delta = ""
    if base_service:
        delta = f" ({(row['service'] - base_service) / base_service * 100:+.2f}% vs base)"
    return (
        f"| {row['scenario']} | {row['n']} | {row['service']:.1f} "
        f"[{row['low']:.1f}, {row['high']:.1f}]{delta} | "
        f"{row['throughput']:.0f} | {row['qc_util'] * 100:.1f}% | "
        f"{row['truck_util'] * 100:.1f}% |"
    )


def build(suffix: str) -> str:
    path = ROOT / "reports" / "tables" / f"phase7_{suffix}_per_replication.csv"
    df = pd.read_csv(path)

    is_full = suffix == "full"
    reps = int(df.groupby("scenario").size().mode().iloc[0])
    sweep = range(4, 41) if is_full else (4, 25, 40)
    lines: list[str] = []
    lines.append("# Phase 7 experiments")
    lines.append("")
    lines.append(
        f"Generated from `reports/tables/phase7_{suffix}_per_replication.csv` by "
        "`scripts/write_phase7_report.py`. Do not edit by hand."
    )
    lines.append("")
    if is_full:
        lines.append(
            "**Status: final results.** 30 replications per scenario, common random "
            "numbers by replication, full truck sweep 4-40."
        )
    else:
        lines.append(
            "**Status: SMOKE PREVIEW ONLY - NOT VALIDATED FINDINGS.** 3 replications "
            "and a coarse truck sweep. Do not quote these numbers as results."
        )
    lines.append("")
    lines.append("## Setup")
    lines.append("")
    lines.append("- 5 simulated weeks, first week deleted as warm-up, 4 measured weeks.")
    lines.append("- Stochastic Erlang(3) arrivals fitted in Phase 2; seeds master+replication.")
    lines.append(f"- {reps} replications per scenario.")
    lines.append("- Two QC non-productive-gap settings are run for every scenario:")
    lines.append("  - `gap0`: mechanism only (no hidden non-productive time).")
    lines.append("  - `gap1.9`: Phase-6 calibrated gap (1.9 min per QC move).")
    lines.append("")
    lines.append("## Baseline (S1, 25 trucks, pooled FCFS)")
    lines.append("")
    lines.append("| Gap | Replications | Mean service (95% CI) | Throughput (TEU/wk) | QC util | Truck util |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    base = {}
    for gap in GAPS:
        b = baseline_stats(df, gap)
        base[gap] = b["mean_ship_service_time_min"][0]
        svc = b["mean_ship_service_time_min"]
        lines.append(
            f"| gap{gap:g} | {svc[3]} | {svc[0]:.1f} [{svc[1]:.1f}, {svc[2]:.1f}] | "
            f"{b['throughput_teu_per_week'][0]:.0f} | "
            f"{b['qc_utilization'][0] * 100:.1f}% | "
            f"{b['truck_utilization'][0] * 100:.1f}% |"
        )
    lines.append("")
    lines.append("QC starvation fraction and wait totals at baseline:")
    lines.append("")
    lines.append("| Gap | QC starvation | Job wait for truck (min, total) | Truck wait for YC (min, total) |")
    lines.append("|---|---:|---:|---:|")
    for gap in GAPS:
        b = baseline_stats(df, gap)
        lines.append(
            f"| gap{gap:g} | {b['qc_starvation_fraction'][0] * 100:.1f}% | "
            f"{b['job_waiting_for_truck_min_total'][0]:,.0f} | "
            f"{b['truck_waiting_for_yc_min_total'][0]:,.0f} |"
        )
    lines.append("")
    lines.append(
        "`job_waiting_for_truck_min_total` is container-job time spent waiting to acquire a "
        "truck from the pool. It is **not** truck time waiting for a quay crane; the "
        "legacy field `truck_waiting_for_qc_min_total` was renamed for this reason."
    )
    lines.append("")
    lines.append("## S2 truck-fleet sweep and knee")
    lines.append("")
    lines.append("| Gap | Knee (2% rule) | Service at 4 | 25 | 40 | Knee |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    knees = {}
    for gap in GAPS:
        frame = s2_rows(df, gap, sweep)
        k = knee(frame)
        knees[gap] = k
        by_trucks = dict(zip(frame["trucks"].astype(int), frame["mean"])) if len(frame) else {}

        def at(t):
            return f"{by_trucks[t]:.1f}" if t in by_trucks else "-"

        lines.append(
            f"| gap{gap:g} | {k if k is not None else 'n/a'} | {at(4)} | {at(25)} | "
            f"{at(40)} | {at(k) if k is not None else '-'} |"
        )
    lines.append("")
    if is_full:
        lines.append(
            "Knee = first fleet size where a further truck improves mean ship service time "
            "by less than 2%. Fleet 25 is the Alexandria configuration; `S2_trucks_25` is "
            "identical to `S1_baseline` by construction and is not a separate result."
        )
    else:
        lines.append(
            "The coarse preview sweep (4/25/40) cannot establish a knee under the "
            "2% rule; run `--full` for the 4-40 sweep."
        )
    lines.append("")
    lines.append("## S4 truck-speed sensitivity")
    lines.append("")
    lines.append("| Scenario | Replications | Mean service (95% CI) | Throughput | QC util | Truck util |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    speed_scenarios = sorted({
        s.split("|")[0] for s in df["scenario"].unique() if s.startswith("S4_speed_")
    })
    for gap in GAPS:
        for scenario in speed_scenarios:
            row = scenario_row(df, scenario, gap)
            if row is None:
                continue
            lines.append(fmt_row(row, base[gap]))
    lines.append("")
    lines.append(
        "Speed multipliers apply to the ASSUMED truck distances (500/350/400 m) with "
        "BORROWED Taranto speeds. A flat response means truck travel is not the binding "
        "constraint at 25 trucks."
    )
    lines.append("")
    lines.append("## S3 / S5 dispatching placeholders (not implemented)")
    lines.append("")
    lines.append(
        "`policy.dispatch` and `policy.qc_reassign_on_side_complete` are inert in the "
        "current model: it runs one pooled-FCFS truck pool and one crane-assignment rule. "
        "These scenarios are emitted with `implemented = 0` and are identical to S1 by "
        "construction. They are reported only to document the gap, and must not be "
        "interpreted as policy effects."
    )
    lines.append("")
    lines.append("| Scenario | Gap | Identical to baseline? | Implemented |")
    lines.append("|---|---|---|---:|")
    for gap in GAPS:
        for scenario in ("S3_dedicated_static", "S3_nearest_available",
                         "S5_pooled_fcfs", "S5_integrated"):
            row = scenario_row(df, scenario, gap)
            if row is None:
                continue
            same = abs(row["service"] - base[gap]) < 1e-9
            lines.append(
                f"| {scenario} | gap{gap:g} | {'yes' if same else 'NO - investigate'} | "
                f"{row['implemented']} |"
            )
    lines.append("")
    lines.append("## Sensitivities")
    lines.append("")
    lines.append("| Scenario | Gap | Replications | Mean service (95% CI) | Throughput | QC util | Truck util |")
    lines.append("|---|---|---:|---:|---:|---:|---:|")
    sens_scenarios = sorted({
        s.split("|")[0] for s in df["scenario"].unique()
        if s.startswith("Sensitivity_")
    })
    for scenario in sens_scenarios:
        for gap in GAPS:
            row = scenario_row(df, scenario, gap)
            if row is None:
                continue
            svc = f"{row['service']:.1f} [{row['low']:.1f}, {row['high']:.1f}]"
            lines.append(
                f"| {scenario} | gap{gap:g} | {row['n']} | {svc} | "
                f"{row['throughput']:.0f} | {row['qc_util'] * 100:.1f}% | "
                f"{row['truck_util'] * 100:.1f}% |"
            )
    lines.append("")
    lines.append(
        "`Sensitivity_max_qcs_3` and `_4` coincide with the baseline because the crane "
        "length rule caps this fleet at 3 QCs per ship; only `max_qcs = 2` binds. "
        "`Sensitivity_distance_1x` is the baseline by definition."
    )
    lines.append("")
    lines.append("## Comparison with 2014 Alexandria observations")
    lines.append("")
    lines.append("| Metric | Observed | gap0 | gap1.9 |")
    lines.append("|---|---:|---:|---:|")
    b0 = baseline_stats(df, 0.0)
    b19 = baseline_stats(df, 1.9)
    lines.append(
        f"| Mean ship service (min) | {REAL_MEAN_SERVICE_MIN:.1f} | "
        f"{b0['mean_ship_service_time_min'][0]:.1f} | "
        f"{b19['mean_ship_service_time_min'][0]:.1f} |"
    )
    lines.append(
        f"| Throughput (TEU/week) | {REAL_THROUGHPUT_TEU_WEEK:.0f} | "
        f"{b0['throughput_teu_per_week'][0]:.0f} | "
        f"{b19['throughput_teu_per_week'][0]:.0f} |"
    )
    lines.append(
        f"| Berth occupancy | {REAL_BERTH_OCCUPANCY * 100:.2f}% | "
        f"{b0['berth_occupancy'][0] * 100:.2f}% | "
        f"{b19['berth_occupancy'][0] * 100:.2f}% |"
    )
    lines.append(
        f"| QC utilisation | {PUB_QC_UTIL_RANGE[0] * 100:.0f}-{PUB_QC_UTIL_RANGE[1] * 100:.0f}% | "
        f"{b0['qc_utilization'][0] * 100:.1f}% | "
        f"{b19['qc_utilization'][0] * 100:.1f}% |"
    )
    lines.append("")
    lines.append(
        "Phase 6 selected `gap1.9` because it matches the observed mean ship service time "
        "within the +/-10% acceptance band on the training split, while `gap0` is about 42% "
        "low. Throughput is close in both gaps because at 25 trucks the terminal clears the "
        "fitted demand either way; it only drops when the fleet is severely undersized."
    )
    lines.append("")
    lines.append("## Limitations")
    lines.append("")
    lines.append(
        "- Truck distances are ASSUMED (500/350/400 m) and truck speeds are BORROWED "
        "from the Taranto case; no Alexandria travel-time data are published."
    )
    lines.append(
        "- QC, truck and yard-crane utilization are whole-run busy minutes scaled by "
        "measured/run weeks (4/5), because resource state is accumulated without "
        "timestamps. They are warm-up-adjusted estimates, not exact post-warm-up integrals."
    )
    lines.append(
        "- Ships still in service when the 5-week horizon ends are excluded from service "
        "time, throughput, berth occupancy and utilization, so very slow configurations "
        "(e.g. 4 trucks) are measured on the ships they managed to finish."
    )
    lines.append(
        "- The non-productive gap is a calibrated scalar (1.9 min/move), not a measured "
        "breakdown/shift model."
    )
    lines.append(
        "- Dispatching policies (S3/S5) are not implemented; those rows carry no policy "
        "information."
    )
    lines.append(
        "- Phase 7 throughput is completed TEU of ships that started after warm-up, "
        "divided by the four measured weeks. It falls when capacity is too low to clear "
        "the demand (for example at 4 trucks) and is demand-limited at the baseline fleet."
    )
    lines.append("")
    lines.append("## Reproduction")
    lines.append("")
    lines.append("```")
    lines.append("python scripts/run_phase7_experiments.py --full --workers 10")
    lines.append(f"python scripts/write_phase7_report.py --suffix {suffix}")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suffix", choices=("quick", "full"), default="full")
    args = parser.parse_args()
    text = build(args.suffix)
    path = ROOT / "reports" / "phase7_experiments.md"
    if args.suffix == "quick":
        path = ROOT / "reports" / "phase7_quick_preview.md"
    path.write_text(text, encoding="utf-8")
    print("Wrote", path)


if __name__ == "__main__":
    main()
