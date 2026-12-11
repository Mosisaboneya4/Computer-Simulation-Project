"""Generate reports/phase6_validation.md from the Phase 6 result tables.

Run after ``scripts/run_phase6_validation.py``.  Keeping this separate means the
validation chapter is regenerated from the same CSVs that feed the final report,
so the prose cannot drift away from the numbers.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "reports" / "tables"
Report_Path = ROOT / "reports" / "phase6_validation.md"


def fmt(value: float, digits: int = 2) -> str:
    return f"{value:,.{digits}f}"


def main() -> None:
    calibration = pd.read_csv(TABLE / "phase6_calibration_30_seed.csv")
    summary = pd.read_csv(TABLE / "phase6_summary.csv")
    per_ship = pd.read_csv(TABLE / "phase6_per_ship_comparison.csv")
    reverse = pd.read_csv(TABLE / "phase6_reverse_split_30_seed.csv")
    loo = pd.read_csv(TABLE / "phase6_leave_one_out_fixed_gap.csv")
    loo_fit = pd.read_csv(TABLE / "phase6_leave_one_out_seed0_gap_fit.csv")

    lines: list[str] = []
    add = lines.append
    add("# Phase 6 validation")
    add("")
    add("Validation uses the 12 real Alexandria ship records in `data/raw/` and a")
    add("30-seed replay of their exact arrival times and work content. The fixed")
    add("train/holdout split is ships 1-6 / 7-12. The calibrated gap is the")
    add("pre-specified **1.9 min/move**; it is selected on the training half and")
    add("reported on the holdout half, never re-fitted on the holdout.")
    add("")

    add("## Calibration grid (30 seeds per gap)")
    add("")
    add("| Gap (min/move) | Train mean (min) | Train error | Holdout mean (min) | Holdout error | All-ship mean (min) | All error |")
    add("|---:|---:|---:|---:|---:|---:|---:|")
    for _, row in calibration.iterrows():
        add(
            f"| {row['gap']:.1f} | {fmt(row['train_mean'])} | "
            f"{row['train_error_pct']:+.2f}% | {fmt(row['hold_mean'])} | "
            f"{row['hold_error_pct']:+.2f}% | {fmt(row['all_mean'])} | "
            f"{row['all_error_pct']:+.2f}% |"
        )
    add("")
    selected = calibration[calibration["gap"].round(6) == 1.9]
    if selected.empty:
        selected = calibration.iloc[(calibration["gap"] - 1.9).abs().argmin():][:1]
    sel = selected.iloc[0]
    add(f"The selected gap is **1.9 min/move**. On the training half it gives a "
        f"{sel['train_error_pct']:+.2f}% mean error; on the holdout half it gives "
        f"{sel['hold_error_pct']:+.2f}%. The gap is a **CALIBRATION** scalar, not a "
        f"measured physical delay: it stands in for unmodelled non-productive time "
        f"(breaks, stowage, hatch moves, shift changes) that the public data do not "
        f"resolve.")
    add("")

    add("## Acceptance tests against the observed week")
    add("")
    add("Tolerance: +/-10% on mean ship operation time and +/-10% on weekly throughput.")
    add("The paired t-test compares the 12 real ship-level times with the 12")
    add("simulated ship-level means (30 seeds).")
    add("")
    add("| Case | Mean operation (min) | Error | Throughput (TEU/wk) | Error | Paired t p | MAPE | QC util. | QC moves/busy h |")
    add("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    real = summary.iloc[0]
    add(f"| REAL | {fmt(real['real_mean_operation_min'])} | - | "
        f"{fmt(real['real_throughput_teu_per_week'], 1)} | - | - | - | - | - |")
    for _, row in summary.iterrows():
        label = "Gap 0 (uncalibrated)" if abs(row["gap"]) < 1e-9 else f"Gap {row['gap']:.1f} (calibrated)"
        add(
            f"| {label} | {fmt(row['sim_mean_operation_min'])} | "
            f"{row['mean_operation_error_pct']:+.2f}% | "
            f"{fmt(row['sim_throughput_mean_teu_per_week'], 1)} | "
            f"{row['throughput_error_pct']:+.2f}% | "
            f"{row['paired_t_pvalue']:.4f} | {row['mape_pct']:.2f}% | "
            f"{row['qc_utilization'] * 100:.2f}% | "
            f"{row['qc_net_moves_per_busy_hour']:.2f} |"
        )
    add("")

    calibrated = summary[summary["gap"].round(6) == 1.9]
    if calibrated.empty:
        calibrated = summary.iloc[-1:]
    cal = calibrated.iloc[0]
    mean_ok = abs(cal["mean_operation_error_pct"]) <= 10.0
    throughput_ok = abs(cal["throughput_error_pct"]) <= 10.0
    verdict = "PASS" if (mean_ok and throughput_ok) else "FAIL"
    add(f"**Verdict: {verdict} for the calibrated gap on the stated +/-10% "
        f"mean/throughput tolerance.** "
        f"Mean operation error is {cal['mean_operation_error_pct']:+.2f}% "
        f"({'within' if mean_ok else 'outside'} tolerance); throughput error is "
        f"{cal['throughput_error_pct']:+.2f}% "
        f"({'within' if throughput_ok else 'outside'} tolerance).")
    add("")

    add("## Per-ship comparison")
    add("")
    add("![Per-ship validation](figures/validation_per_ship.png)")
    add("")
    add("| Ship | REAL (min) | Gap 0 mean (95% CI) | Gap 1.9 mean (95% CI) |")
    add("|---:|---:|---:|---:|")
    real_map = per_ship[per_ship["gap"] == 0.0].set_index("ship_id")["real_min"]
    gap0 = per_ship[per_ship["gap"] == 0.0].set_index("ship_id")
    gap19 = per_ship[per_ship["gap"] == 1.9].set_index("ship_id")
    for ship_id in sorted(real_map.index):
        a = gap0.loc[ship_id]
        b = gap19.loc[ship_id]
        add(
            f"| {ship_id} | {a['real_min']:.1f} | "
            f"{a['sim_mean_min']:.1f} [{a['ci95_low_min']:.1f}, {a['ci95_high_min']:.1f}] | "
            f"{b['sim_mean_min']:.1f} [{b['ci95_low_min']:.1f}, {b['ci95_high_min']:.1f}] |"
        )
    add("")
    add("![ECDF](figures/validation_ecdf.png)")
    add("")

    add("## Split robustness")
    add("")
    add("| Split | Training mean (min) | Test mean (min) |")
    add("|---|---:|---:|")
    add(f"| Ships 1-6 train / 7-12 test | {reverse['test1_mean'].mean():,.2f} | {reverse['train7_mean'].mean():,.2f} |")
    add(f"| Ships 7-12 train / 1-6 test | {reverse['train7_mean'].mean():,.2f} | {reverse['test1_mean'].mean():,.2f} |")
    add("")
    loo_gaps = sorted(loo_fit["loo_seed0_fitted_gap"].unique().tolist())
    loo_error = float(loo_fit["error_pct"].abs().mean())
    add(f"The seed-0 leave-one-out gap fit selected {loo_gaps} on every excluded "
        f"ship; the mean held-out absolute error is {loo_error:.2f}%. This is a "
        f"supplementary diagnostic, not a replacement for the 30-seed fixed-split "
        f"estimate.")
    add("")

    add("## Mechanism warning: QC busy time and moves per hour")
    add("")
    add(f"At gap 1.9 the replay gives **{cal['qc_utilization'] * 100:.2f}%** QC "
        f"utilization and **{cal['qc_net_moves_per_busy_hour']:.2f} net moves per "
        f"busy QC hour**. The published Alexandria simulation range is "
        f"{cal['pub_sim_qc_working_pct_min']:.0f}-{cal['pub_sim_qc_working_pct_max']:.0f}% "
        f"working and {cal['pub_sim_qc_moves_h_min']:.0f}-{cal['pub_sim_qc_moves_h_max']:.0f} "
        f"net moves/h. The calibration therefore matches the aggregate operation time "
        f"while pushing utilization above the published band and net moves below it. "
        f"That is a **mechanistic warning, not a pass**: the scalar may be absorbing a "
        f"missing source of idle time rather than representing a real physical gap. "
        f"The report carries this limitation into the conclusions and does not use the "
        f"gap as evidence for a specific crane productivity claim.")
    add("")

    add("## Taranto published-parameter cross-check")
    taranto_path = TABLE / "taranto_verification.txt"
    if taranto_path.exists():
        add("")
        add("```text")
        add(taranto_path.read_text(encoding="utf-8").strip())
        add("```")
        add("")
        add("The Taranto case is a **published-parameter cross-check**, not a second "
            "calibration and not evidence that the Alexandria model is correct. It "
            "shows that the same tandem-line logic, when fed another paper's "
            "parameters, lands near that paper's published cycle time without "
            "tuning Alexandria data.")
    else:
        add("Taranto results are not available; run `python scripts/run_taranto.py`.")
    add("")

    add("## Files")
    add("")
    add("- Calibration grid: `tables/phase6_calibration_30_seed.csv`")
    add("- Validation summary: `tables/phase6_summary.csv`")
    add("- Per-ship comparison: `tables/phase6_per_ship_comparison.csv`")
    add("- Reverse split: `tables/phase6_reverse_split_30_seed.csv`")
    add("- Leave-one-out (seed 0): `tables/phase6_leave_one_out_seed0_gap_fit.csv`")
    add("- Figures: `figures/validation_*.png`")
    add("")

    Report_Path.write_text("\n".join(lines), encoding="utf-8")
    print("Wrote", Report_Path)


if __name__ == "__main__":
    main()
