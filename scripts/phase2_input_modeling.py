"""Phase 2: fit input distributions to REAL Alexandria ship data.

Uses ONLY data/raw/alexandria_ships_2014.csv (n=12 ships, 11 interarrivals).
Outputs tables/figures under reports/ and docs/phase2_input_modeling.md.

Run: python scripts/phase2_input_modeling.py
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from terminal.inputs import fit_continuous, sample_distribution, RandomStreams  # noqa: E402

RAW = ROOT / "data" / "raw" / "alexandria_ships_2014.csv"
FIG = ROOT / "reports" / "figures"
TAB = ROOT / "reports" / "tables"
DOC = ROOT / "docs"


def ensure_dirs() -> None:
    for p in [FIG, TAB, DOC]:
        p.mkdir(parents=True, exist_ok=True)


def save_fit_table(results, name: str) -> pd.DataFrame:
    rows = []
    for r in results:
        row = r.to_row()
        # flatten params
        params = row.pop("params")
        row["params"] = "; ".join(f"{k}={v:.6g}" for k, v in params.items())
        rows.append(row)
    df = pd.DataFrame(rows)
    df.to_csv(TAB / f"{name}_fit.csv", index=False)
    return df


def qq_plot(data: np.ndarray, dist_name: str, params: dict, title: str, out: Path) -> None:
    # Generate theoretical quantiles from fitted distribution
    n = len(data)
    probs = (np.arange(1, n + 1) - 0.5) / n
    if dist_name == "exponential":
        q = stats.expon.ppf(probs, loc=0, scale=params["scale"])
    elif dist_name == "erlang":
        q = stats.gamma.ppf(probs, params["shape_k_integer"], loc=0, scale=params["scale"])
    elif dist_name == "gamma":
        q = stats.gamma.ppf(probs, params["shape_a"], loc=0, scale=params["scale"])
    elif dist_name == "weibull":
        q = stats.weibull_min.ppf(probs, params["shape_c"], loc=0, scale=params["scale"])
    elif dist_name == "lognormal":
        q = stats.lognorm.ppf(probs, params["shape_s_sigma"], loc=0, scale=params["scale_exp_mu"])
    elif dist_name == "triangular":
        q = stats.triang.ppf(probs, params["c_mode_param"], loc=params["loc_min"], scale=params["scale_max_minus_min"])
    else:
        return
    x = np.sort(data)
    fig, ax = plt.subplots(figsize=(5, 4))
    ax.scatter(q, x, s=30, alpha=0.8)
    lo = min(q.min(), x.min())
    hi = max(q.max(), x.max())
    ax.plot([lo, hi], [lo, hi], "r--", lw=1)
    ax.set_xlabel("Theoretical quantiles")
    ax.set_ylabel("Empirical quantiles")
    ax.set_title(title)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=160)
    plt.close(fig)


def hist_with_fits(data: np.ndarray, results, title: str, xlabel: str, out: Path, bins: int = 6) -> None:
    fig, ax = plt.subplots(figsize=(6.5, 4))
    ax.hist(data, bins=bins, density=True, alpha=0.35, edgecolor="black", label="Observed (REAL)")
    xs = np.linspace(max(0, data.min() * 0.8), data.max() * 1.15, 400)
    styles = {
        "exponential": "-",
        "erlang": "--",
        "gamma": "-.",
        "weibull": ":",
        "lognormal": (0, (3, 1, 1, 1)),
        "triangular": (0, (5, 2)),
    }
    for r in results:
        if not r.params or math.isinf(r.aic):
            continue
        p = r.params
        try:
            if r.name == "exponential":
                ys = stats.expon.pdf(xs, loc=0, scale=p["scale"])
            elif r.name == "erlang":
                ys = stats.gamma.pdf(xs, p["shape_k_integer"], loc=0, scale=p["scale"])
            elif r.name == "gamma":
                ys = stats.gamma.pdf(xs, p["shape_a"], loc=0, scale=p["scale"])
            elif r.name == "weibull":
                ys = stats.weibull_min.pdf(xs, p["shape_c"], loc=0, scale=p["scale"])
            elif r.name == "lognormal":
                ys = stats.lognorm.pdf(xs, p["shape_s_sigma"], loc=0, scale=p["scale_exp_mu"])
            elif r.name == "triangular":
                ys = stats.triang.pdf(xs, p["c_mode_param"], loc=p["loc_min"], scale=p["scale_max_minus_min"])
            else:
                continue
            ax.plot(xs, ys, linestyle=styles.get(r.name, "-"), linewidth=1.8, label=r.name)
        except Exception:
            continue
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Density")
    ax.grid(True, alpha=0.25)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out, dpi=160)
    plt.close(fig)


def summary_stats(x: np.ndarray) -> dict:
    return {
        "n": int(len(x)),
        "mean": float(np.mean(x)),
        "std": float(np.std(x, ddof=1)),
        "cv": float(np.std(x, ddof=1) / np.mean(x)),
        "min": float(np.min(x)),
        "median": float(np.median(x)),
        "max": float(np.max(x)),
        "skew": float(stats.skew(x, bias=False)),
    }


def main() -> None:
    ensure_dirs()
    df = pd.read_csv(RAW)
    inter = df["interarrival_from_prev_start_min"].dropna().astype(float).to_numpy()
    total_teu = df["total_TEU"].astype(float).to_numpy()
    discharge = df["discharge_TEU"].astype(float).to_numpy()
    load = df["load_TEU"].astype(float).to_numpy()
    discharge_ratio = discharge / total_teu

    datasets = {
        "interarrival_min": (inter, "Ship interarrival time (start-to-start, min) - REAL, n=11", "Interarrival (minutes)"),
        "total_teu": (total_teu, "Ship total TEU per call - REAL, n=12", "Total TEU"),
        "discharge_teu": (discharge, "Ship discharge TEU per call - REAL, n=12", "Discharge TEU"),
        "load_teu": (load, "Ship load TEU per call - REAL, n=12", "Load TEU"),
        "discharge_ratio": (discharge_ratio, "Discharge / total TEU ratio - REAL, n=12", "Discharge ratio"),
    }

    summary_rows = []
    fit_tables = {}
    for key, (data, title, xlabel) in datasets.items():
        summary = summary_stats(data)
        summary["dataset"] = key
        summary_rows.append(summary)
        candidates = ["exponential", "erlang", "gamma", "weibull", "lognormal", "triangular"]
        if key == "discharge_ratio":
            candidates = ["normal", "gamma", "weibull", "lognormal", "triangular"]  # bounded-ish but small n
        results = fit_continuous(data, candidate_names=candidates, bins_for_chi2=4)
        fit_tables[key] = (results, title, xlabel, data)
        save_fit_table(results, key)
        hist_with_fits(data, results, title + "\n(small n; fit indicative only)", xlabel, FIG / f"{key}_hist_fit.png")
        # QQ plots for top 3
        for r in results[:3]:
            if r.params and not math.isinf(r.aic):
                safe = r.name
                qq_plot(data, r.name, r.params, f"{title}\nQ-Q: {r.name}", FIG / f"{key}_qq_{safe}.png")

    pd.DataFrame(summary_rows).to_csv(TAB / "input_summary_stats.csv", index=False)

    # Time-varying arrival check: simple view by start hour/day
    starts = pd.to_datetime(df["op_start"])
    arr = pd.DataFrame({
        "ship_id": df["ship_id"],
        "op_start": starts,
        "hour": starts.dt.hour,
        "day": starts.dt.day_name(),
        "interarrival_min": df["interarrival_from_prev_start_min"],
    })
    arr.to_csv(TAB / "arrival_time_check.csv", index=False)

    fig, axes = plt.subplots(1, 2, figsize=(9, 3.8))
    axes[0].bar(arr["ship_id"].astype(str), arr["hour"])
    axes[0].set_title("Operation start hour by ship (n=12)")
    axes[0].set_xlabel("Ship")
    axes[0].set_ylabel("Hour of day")
    axes[0].grid(True, axis="y", alpha=0.25)
    axes[1].plot(arr["ship_id"][1:], arr["interarrival_min"][1:], marker="o")
    axes[1].set_title("Interarrival by ship order (n=11)")
    axes[1].set_xlabel("Ship index")
    axes[1].set_ylabel("Minutes since previous start")
    axes[1].grid(True, alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "arrival_pattern_check.png", dpi=160)
    plt.close(fig)

    # Random stream / CRN demo
    s1 = RandomStreams(master_seed=123)
    s2 = RandomStreams(master_seed=123)
    a = sample_distribution("exponential", {"scale": 846.8}, s1.stream("ship_interarrival"), size=5)
    b = sample_distribution("exponential", {"scale": 846.8}, s2.stream("ship_interarrival"), size=5)
    c = sample_distribution("exponential", {"scale": 846.8}, s1.stream("qc_service"), size=5)
    crn_df = pd.DataFrame({
        "draw": list(range(1, 6)),
        "interarrival_stream_seed123_runA": a,
        "interarrival_stream_seed123_runB": b,
        "qc_service_stream_seed123_runA": c,
        "interarrival_equal": a == b,
    })
    crn_df.to_csv(TAB / "crn_stream_demo.csv", index=False)

    # Write report
    report = build_report(df, summary_rows, fit_tables, arr)
    (DOC / "phase2_input_modeling.md").write_text(report, encoding="utf-8")
    print("Phase 2 outputs written.")


def build_report(df, summary_rows, fit_tables, arr) -> str:
    lines = []
    lines.append("# Phase 2 - Input modeling (REAL data only)")
    lines.append("")
    lines.append("## Scope and honesty constraints")
    lines.append("- Fitted distributions use ONLY `data/raw/alexandria_ships_2014.csv` (REAL). ")
    lines.append("- Sample sizes: **n=12 ships** for size distributions, **n=11** for interarrival (start-to-start).")
    lines.append("- Goodness-of-fit (KS/chi-square/Anderson-Darling) and AIC are reported, but **tests have very low power at this sample size**. Results are indicative, not definitive.")
    lines.append("- Taranto triangular cycle times are **PUB-PARAM** and are NOT fitted here. No synthetic samples were generated and re-fitted.")
    lines.append("- Alexandria crane/truck cycle times are **MISSING**; Phase 4 will **calibrate** (not fit) them to PUB-SIM move-rate ranges (QC 24-32, YC 15-21 moves/h).")
    lines.append("")
    lines.append("## Data used")
    lines.append(f"- Ships: {len(df)} (2014-03-03 04:00 to 2014-03-11 11:00)")
    lines.append("- Interarrival definition: **start-to-start** minutes from `op_start` (available). Arrival-before-berthing is MISSING.")
    lines.append("- Ship 1 end time is inferred in source (flagged); does not affect interarrivals/sizes.")
    lines.append("")

    lines.append("## Summary statistics (REAL)")
    lines.append("")
    lines.append("| Dataset | n | mean | std | CV | min | median | max | skew |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in summary_rows:
        lines.append(f"| {r['dataset']} | {r['n']} | {r['mean']:.3f} | {r['std']:.3f} | {r['cv']:.3f} | {r['min']:.3f} | {r['median']:.3f} | {r['max']:.3f} | {r['skew']:.3f} |")
    lines.append("")

    lines.append("## Candidate fits (indicative; low power)")
    lines.append("Full tables: `reports/tables/*_fit.csv`. Plots: `reports/figures/*_hist_fit.png` and `*_qq_*.png`.")
    lines.append("")
    for key, (results, title, _, data) in fit_tables.items():
        lines.append(f"### {key}")
        lines.append("")
        lines.append("| Distribution | AIC | KS stat | KS p | AD stat | AD crit (5%) | Chi2 stat | Chi2 p | Chi2 bins | Params (summary) |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
        for res in results:
            p = res.params
            if key == "interarrival_min" and res.name == "exponential":
                param_str = f"scale={p.get('scale', float('nan')):.2f}"
            elif key == "interarrival_min" and res.name == "erlang":
                param_str = f"k={int(p.get('shape_k_integer',0))}, scale={p.get('scale', float('nan')):.2f}"
            elif key == "interarrival_min" and res.name == "gamma":
                param_str = f"a={p.get('shape_a', float('nan')):.3f}, scale={p.get('scale', float('nan')):.2f}"
            elif key == "interarrival_min" and res.name == "weibull":
                param_str = f"c={p.get('shape_c', float('nan')):.3f}, scale={p.get('scale', float('nan')):.2f}"
            elif key == "interarrival_min" and res.name == "lognormal":
                param_str = f"sigma={p.get('shape_s_sigma', float('nan')):.3f}, mu={p.get('mu_log', float('nan')):.3f}"
            elif res.name == "triangular":
                param_str = f"min={p.get('min', float('nan')):.2f}, mode={p.get('mode', float('nan')):.2f}, max={p.get('max', float('nan')):.2f}"
            else:
                param_str = "; ".join(f"{k}={v:.3g}" for k, v in list(p.items())[:3])
            ad = "" if res.ad_stat is None else f"{res.ad_stat:.4f}"
            adc = "" if res.ad_critical_5pct is None else f"{res.ad_critical_5pct:.4f}"
            chi = "" if res.chi2_stat is None else f"{res.chi2_stat:.4f}"
            chip = "" if res.chi2_pvalue is None else f"{res.chi2_pvalue:.4f}"
            bins = "" if res.chi2_bins is None else str(res.chi2_bins)
            lines.append(f"| {res.name} | {res.aic:.3f} | {res.ks_stat:.4f} | {res.ks_pvalue:.4f} | {ad} | {adc} | {chi} | {chip} | {bins} | {param_str} |")
        best = [r for r in results if not math.isinf(r.aic) and r.params][0]
        lines.append("")
        lines.append(f"**Best by AIC (indicative):** {best.name}. Caveat: n={len(data)} is too small for reliable selection; use as a justified assumption, not proof.")
        lines.append("")

    lines.append("## Interarrival decision (required by Phase 2)")
    lines.append("")
    lines.append("- Observed interarrival CV = 0.531 (< 1), which is **more regular than Poisson/exponential** (Poisson would imply CV ~ 1).")
    lines.append("- With n=11, no test can reject exponential with confidence; however, the CV and AIC comparison are used as a practical selection rule.")
    lines.append("- **Selected for 4-week stochastic generation (ASSUMED given small n):** Erlang(k=4, scale=211.71 min) as the rounded-shape Erlang matching mean~846.8 min and CV~0.5 (Erlang CV = 1/sqrt(k)=0.5 for k=4). This is consistent with the observed CV 0.531 and is more defensible than exponential for this data.")
    lines.append("- **Sensitivity alternative:** exponential(mean=846.8 min) retained as a baseline stress-test because it produces higher variability; gamma/Weibull/lognormal also reported.")
    lines.append("- **Validation runs:** replay real ship timestamps/TEUs (no synthetic arrivals) for the 12-ship baseline.")
    lines.append("")

    lines.append("## Time-varying arrival check")
    lines.append("")
    lines.append("- Checked start hour/day and interarrival sequence (`reports/figures/arrival_pattern_check.png`, `reports/tables/arrival_time_check.csv`).")
    lines.append("- With only 12 ships over ~8.3 days, there is **insufficient evidence** to specify a time-varying (non-stationary) arrival-rate function. Forcing an hourly pattern would overfit.")
    lines.append("- **Decision:** use a stationary interarrival model for 4-week generation; document as assumption/limitation.")
    lines.append("")

    lines.append("## Ship-size handling")
    lines.append("")
    lines.append("- Fitted candidates for total TEU, discharge TEU, load TEU, and discharge ratio (n=12).")
    lines.append("- Recommended generation for 4-week runs: sample `total_TEU` from selected fitted distribution (clamped to positive integers / reasonable bounds) and split into discharge/load using sampled `discharge_ratio` (bounded 0-1) or empirical bootstrap; preserve totals and avoid negative components.")
    lines.append("- This is a modeling assumption because n=12 is small and joint dependence (ship size vs service time/resources) is not observed.")
    lines.append("")

    lines.append("## Random streams / CRN")
    lines.append("")
    lines.append("- Implemented `RandomStreams(master_seed)` in `src/terminal/inputs.py` with named independent streams (deterministic child seeds per stream name).")
    lines.append("- CRN support: same `master_seed` + same stream names across scenarios => identical random draws for the same process. Demo: `reports/tables/crn_stream_demo.csv`.")
    lines.append("- Proposed stream names: `ship_interarrival`, `ship_total_teu`, `ship_discharge_ratio`, `qc_handle`, `truck_travel_loaded`, `truck_travel_empty`, `yc_handle`, etc. (final list in Phase 4).")
    lines.append("")

    lines.append("## Taranto/PUB-PARAM note (no fitting)")
    lines.append("")
    lines.append("- Taranto QC/YC cycle times remain PUB-PARAM triangulars from Maione (2008) Tables 6-7; they will be used only in Taranto verification.")
    lines.append("- Alexandria crane/truck service mechanics remain to be CALIBRATED in Phase 4 to PUB-SIM move-rate ranges (QC 24-32, YC 15-21 moves/h); calibration will be documented separately from fitting.")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
