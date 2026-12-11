"""Streamlit dashboard and demo for the Alexandria container-terminal DES.

Run from the repository root:

    streamlit run dashboard/app.py

Pages
-----
1. Overview        validation vs observed data and baseline KPI cards
2. Truck fleet     S2 sweep with 95% CI and the 2% knee
3. Scenarios       S3/S4/S5/S6 comparison, paired differences, cost grid
4. What-if         interactive single replication (clearly labelled as such)
5. Animation       replay timeline and ship Gantt
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from terminal.config import default_alexandria  # noqa: E402
from terminal.model import TerminalModel  # noqa: E402

TABLE_DIR = ROOT / "reports" / "tables"
FIG_DIR = ROOT / "reports" / "figures"

st.set_page_config(page_title="Alexandria terminal DES", layout="wide")


@st.cache_data
def load_csv(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    return pd.read_csv(path)


def summary() -> pd.DataFrame | None:
    return load_csv(TABLE_DIR / "phase7_full_kpi_summary.csv")


def scenario_label(name: str) -> str:
    return name.split("|")[0]


def gap_of(name: str) -> str:
    parts = name.split("|")
    return parts[1] if len(parts) > 1 else "gap?"


def metric(summary_df: pd.DataFrame, scenario: str, gap: str, column: str) -> float | None:
    row = summary_df[
        (summary_df["scenario"] == f"{scenario}|{gap}")
    ]
    if row.empty:
        return None
    return float(row[f"{column}_mean"].iloc[0])


def overview() -> None:
    st.title("Alexandria container terminal - discrete-event simulation")
    st.caption(
        "Tandem line ship -> berth -> quay crane -> yard truck -> yard crane, with explicit "
        "blocking. Baseline: 3 berths, 5 QCs, 25 tractors, gap 1.9 min/move."
    )

    s = summary()
    validation = load_csv(TABLE_DIR / "phase6_summary.csv")

    if s is not None:
        base = s[s["scenario"] == "S1_baseline|gap1.9"]
        if not base.empty:
            row = base.iloc[0]
            cols = st.columns(5)
            cols[0].metric("Mean ship service", f"{row['mean_ship_service_time_min_mean']:.1f} min")
            cols[1].metric("Throughput", f"{row['throughput_teu_per_week_mean']:,.0f} TEU/wk")
            cols[2].metric("QC utilization", f"{row['qc_utilization_mean'] * 100:.1f}%")
            cols[3].metric("Truck utilization", f"{row['truck_utilization_mean'] * 100:.1f}%")
            cols[4].metric("Replications", f"{int(row['replications'])}")
            st.caption(
                "Stochastic baseline over four measured weeks (first week deleted), "
                "30 replications. The animation tab replays the same configuration on "
                "the 12 real ship timestamps."
            )

    st.subheader("Validation against the 12 real ship records (2014)")
    if validation is None:
        st.info("Run `python scripts/run_phase6_validation.py` to generate validation tables.")
    else:
        show = validation[[
            "gap", "real_mean_operation_min", "sim_mean_operation_min",
            "mean_operation_error_pct", "sim_throughput_mean_teu_per_week",
            "throughput_error_pct", "qc_utilization", "paired_t_pvalue",
        ]].copy()
        show.columns = [
            "Gap (min/move)", "Observed mean (min)", "Simulated mean (min)",
            "Mean error %", "Throughput (TEU/wk)", "Throughput error %",
            "QC util.", "Paired t p-value",
        ]
        st.dataframe(show.style.format({
            "Gap (min/move)": "{:.1f}",
            "Observed mean (min)": "{:.1f}",
            "Simulated mean (min)": "{:.1f}",
            "Mean error %": "{:+.1f}%",
            "Throughput (TEU/wk)": "{:,.0f}",
            "Throughput error %": "{:+.1f}%",
            "QC util.": "{:.1%}",
            "Paired t p-value": "{:.3f}",
        }), width="stretch", hide_index=True)
        st.caption(
            "gap0 is the mechanism-only baseline; gap1.9 is the calibrated non-productive "
            "gap. The calibration matches mean service time but pushes QC utilisation "
            "above the published 38-41% range and net moves below 24-32/h - see the "
            "report's validation chapter."
        )

    st.subheader("What the model predicts")
    st.markdown(
        "- At the baseline fleet the terminal is demand-limited, not truck-limited.\n"
        "- Faster trucks barely move yard throughput; adding trucks helps only while "
        "the quay crane is waiting for a tractor.\n"
        "- The binding constraint shifts to crane assignment and yard-crane service, "
        "which is why the integrated-dispatch scenario matters."
    )
    if (FIG_DIR / "phase7_s2_service_throughput.png").exists():
        st.image(str(FIG_DIR / "phase7_s2_service_throughput.png"), caption="S2 truck-fleet sweep")


def truck_page() -> None:
    st.title("Truck-fleet sweep (S2)")
    s = summary()
    if s is None:
        st.info("Run the full Phase 7 experiments first.")
        return
    gap_options = [g for g in ("gap1.9", "gap0") if g in set(s["gap_setting"])]
    gap = st.radio("Gap setting", gap_options, horizontal=True)
    sub = s[(s["gap_setting"] == gap)
            & s["scenario"].str.startswith("S2_trucks_")].copy()
    if sub.empty:
        st.warning("No S2 rows for this gap.")
        return
    sub["trucks"] = sub["scenario"].str.extract(r"S2_trucks_(\d+)").astype(int)
    sub = sub.sort_values("trucks")
    base = alt.Chart(sub).encode(x=alt.X("trucks:Q", title="Truck fleet"))
    band = base.mark_area(opacity=0.18, color="#5b4b8a").encode(
        y=alt.Y("mean_ship_service_time_min_ci95_low:Q", title="Mean ship service (min)"),
        y2="mean_ship_service_time_min_ci95_high:Q",
    )
    line = base.mark_line(point=True, color="#5b4b8a").encode(
        y="mean_ship_service_time_min_mean:Q",
        tooltip=["trucks", "mean_ship_service_time_min_mean", "throughput_teu_per_week_mean"],
    )
    st.altair_chart((band + line).properties(height=380), width="stretch")

    st.subheader("Marginal improvement")
    sub["improvement_pct"] = -sub["mean_ship_service_time_min_mean"].pct_change() * 100
    st.dataframe(
        sub[["trucks", "mean_ship_service_time_min_mean", "improvement_pct",
             "throughput_teu_per_week_mean", "truck_utilization_mean",
             "qc_blocked_fraction_mean"]]
        .rename(columns={
            "mean_ship_service_time_min_mean": "Mean service (min)",
            "improvement_pct": "Improvement vs previous (%)",
            "throughput_teu_per_week_mean": "Throughput (TEU/wk)",
            "truck_utilization_mean": "Truck util.",
            "qc_blocked_fraction_mean": "QC blocked fraction",
        })
        .style.format({
            "Mean service (min)": "{:.1f}",
            "Improvement vs previous (%)": "{:.2f}",
            "Throughput (TEU/wk)": "{:,.0f}",
            "Truck util.": "{:.1%}",
            "QC blocked fraction": "{:.1%}",
        }),
        width="stretch", hide_index=True,
    )
    st.caption(
        "The knee is the smallest fleet whose mean service time is within 2% of the "
        "best observed mean. Throughput is demand-limited once the quay is cleared."
    )


def scenario_page() -> None:
    st.title("Policy and capacity scenarios")
    s = summary()
    if s is None:
        st.info("Run the full Phase 7 experiments first.")
        return
    gap_options = [g for g in ("gap1.9", "gap0") if g in set(s["gap_setting"])]
    gap = st.radio("Gap setting", gap_options, horizontal=True)
    sub = s[s["gap_setting"] == gap].copy()
    sub["scenario"] = sub["scenario"].map(scenario_label)
    sub = sub[~sub["scenario"].str.startswith(("S2_", "S1_"))]
    if sub.empty:
        st.warning("No scenario rows.")
        return

    chosen = st.multiselect(
        "Scenarios", sorted(sub["scenario"].unique()),
        default=[x for x in sorted(sub["scenario"].unique())
                 if x.startswith(("S3_", "S5_"))][:4],
    )
    view = sub[sub["scenario"].isin(chosen)] if chosen else sub
    st.dataframe(
        view[["scenario", "replications", "mean_ship_service_time_min_mean",
              "mean_ship_service_time_min_ci95_low", "mean_ship_service_time_min_ci95_high",
              "throughput_teu_per_week_mean", "qc_utilization_mean",
              "truck_utilization_mean", "qc_blocked_fraction_mean"]]
        .rename(columns={
            "scenario": "Scenario", "replications": "n",
            "mean_ship_service_time_min_mean": "Service mean",
            "mean_ship_service_time_min_ci95_low": "CI low",
            "mean_ship_service_time_min_ci95_high": "CI high",
            "throughput_teu_per_week_mean": "TEU/wk",
            "qc_utilization_mean": "QC util.",
            "truck_utilization_mean": "Truck util.",
            "qc_blocked_fraction_mean": "QC blocked",
        })
        .style.format({
            "Service mean": "{:.1f}", "CI low": "{:.1f}", "CI high": "{:.1f}",
            "TEU/wk": "{:,.0f}", "QC util.": "{:.1%}", "Truck util.": "{:.1%}",
            "QC blocked": "{:.1%}",
        }),
        width="stretch", hide_index=True,
    )

    chart = alt.Chart(view).mark_bar().encode(
        x=alt.X("scenario:N", sort="-y", title=None),
        y=alt.Y("mean_ship_service_time_min_mean:Q", title="Mean ship service (min)"),
        color=alt.Color("scenario:N", legend=None),
        tooltip=["scenario", "mean_ship_service_time_min_mean", "throughput_teu_per_week_mean"],
    ).properties(height=360)
    st.altair_chart(chart, width="stretch")

    st.subheader("Normalised weekly cost and service constraint")
    grid = sub[sub["scenario"].str.startswith("S6_grid_")].copy()
    if not grid.empty:
        grid["trucks"] = grid["scenario"].str.extract(r"t(\d+)").astype(float)
        grid["qcs"] = grid["scenario"].str.extract(r"q(\d+)").astype(float)
        grid["cost"] = grid["trucks"] * 1.0 + grid["qcs"] * 3.0 + 8 * 1.5
        grid["feasible"] = (
            (grid["mean_ship_service_time_min_mean"] <= 1040.7)
            & (grid["throughput_teu_per_week_mean"] >= 8577.9)
        )
        st.dataframe(
            grid[["trucks", "qcs", "cost", "mean_ship_service_time_min_mean",
                  "throughput_teu_per_week_mean", "feasible"]]
            .sort_values(["feasible", "cost"], ascending=[False, True])
            .rename(columns={
                "trucks": "Trucks", "qcs": "QCs", "cost": "Cost units/wk",
                "mean_ship_service_time_min_mean": "Service (min)",
                "throughput_teu_per_week_mean": "TEU/wk",
            })
            .style.format({
                "Cost units/wk": "{:.1f}", "Service (min)": "{:.1f}",
                "TEU/wk": "{:,.0f}",
            }),
            width="stretch", hide_index=True,
        )
        st.caption(
            "Cost ratios are ASSUMED and normalised (truck 1, QC 3, yard crane 1.5). "
            "Only the break-even ratio is interpretable, not the absolute cost."
        )


def what_if() -> None:
    st.title("What-if playground")
    st.warning(
        "This runs ONE stochastic replication (2 weeks, first week deleted) for "
        "illustration. It is not a confidence interval and must not be quoted as an "
        "experimental result; use the full tables for decisions."
    )
    col1, col2, col3 = st.columns(3)
    trucks = col1.slider("Trucks", 4, 40, 25)
    qcs = col2.slider("Quay cranes", 3, 7, 5)
    gap = col3.selectbox("Non-productive gap (min/move)", [1.9, 0.0], index=0)
    speed = st.slider("Truck speed multiplier", 0.8, 1.5, 1.0, 0.05)
    policy = st.selectbox(
        "Crane assignment",
        ["dynamic", "reserve_at_berth"],
        format_func=lambda x: "Dynamic pooled" if x == "dynamic" else "Dedicated pair",
    )

    if st.button("Run single replication", type="primary"):
        cfg = default_alexandria()
        cfg.arrival.mode = "stochastic"
        cfg.sim.horizon_hours = 2 * 7 * 24
        cfg.sim.warmup_hours = 7 * 24
        cfg.trucks.count = trucks
        cfg.qc.count = qcs
        cfg.qc.non_productive_gap_min = gap
        cfg.trucks.speed_multiplier = speed
        cfg.policy.qc_assignment = policy
        cfg.sim.scenario_name = "what_if"
        with st.spinner("Running 2 simulated weeks..."):
            model = TerminalModel(cfg, replication=0)
            kpi = model.run()
        c = st.columns(5)
        c[0].metric("Mean ship service", f"{kpi.mean_ship_service_time_min:.1f} min")
        c[1].metric("Throughput", f"{kpi.throughput_teu_per_week:,.0f} TEU/wk")
        c[2].metric("QC util.", f"{kpi.qc_utilization * 100:.1f}%")
        c[3].metric("Truck util.", f"{kpi.truck_utilization * 100:.1f}%")
        c[4].metric("QC starvation", f"{kpi.qc_starvation_fraction * 100:.1f}%")
        st.caption(
            f"Scenario: {trucks} trucks, {qcs} QCs, gap {gap}, speed x{speed:.2f}, "
            f"{policy} assignment. Service SLA = 1040.7 min, throughput SLA = 8577.9 TEU/wk."
        )


def animation_page() -> None:
    st.title("Terminal animation (replay of the 12 real ships)")
    timeline = load_csv(TABLE_DIR / "demo_timeline.csv")
    ships = load_csv(TABLE_DIR / "demo_ships.csv")
    if timeline is None:
        st.info("Run `python scripts/make_demo_timeline.py` first.")
        return

    times = timeline["time_hours"].tolist()
    max_hour = int(min(9 * 24, max(times)))
    window = st.slider("Show first N simulated hours", 24, max_hour, min(120, max_hour), 12)
    view = timeline[timeline["time_hours"] <= window].copy()

    frame = st.slider("Snapshot (hours)", 0.0, float(window), float(window), 1.0)
    row = view.iloc[(view["time_hours"] - frame).abs().argmin()]
    st.caption(f"t = {row['time_hours']:.1f} h | ships waiting: {int(row['queue'])}")

    bars = pd.DataFrame({
        "resource": ["QC busy", "QC blocked", "QC idle", "Trucks busy", "Trucks blocked", "Berth busy", "YC busy"],
        "count": [row["qc_busy"], row["qc_blocked"], row["qc_idle"],
                  row["truck_busy"], row["truck_blocked"], row["berth_busy"], row["yc_busy"]],
    })
    chart = alt.Chart(bars).mark_bar().encode(
        x=alt.X("resource:N", sort=None, title=None),
        y=alt.Y("count:Q", title="Units"),
        color=alt.Color("resource:N", legend=None),
        tooltip=["resource", "count"],
    ).properties(height=320, title=f"Resource snapshot at {row['time_hours']:.1f} h")
    st.altair_chart(chart, width="stretch")

    if st.button("Play 24-hour animation"):
        placeholder = st.empty()
        start = max(0.0, frame - 12.0)
        for i in range(24):
            t = start + i
            snap = view.iloc[(view["time_hours"] - t).abs().argmin()]
            frame_df = pd.DataFrame({
                "resource": ["QC busy", "QC blocked", "QC idle", "Trucks busy", "Trucks blocked", "Berth busy", "YC busy"],
                "count": [snap["qc_busy"], snap["qc_blocked"], snap["qc_idle"],
                          snap["truck_busy"], snap["truck_blocked"],
                          snap["berth_busy"], snap["yc_busy"]],
            })
            ch = alt.Chart(frame_df).mark_bar().encode(
                x=alt.X("resource:N", sort=None, title=None),
                y=alt.Y("count:Q", title="Units", scale=alt.Scale(domain=[0, 25])),
                color=alt.Color("resource:N", legend=None),
            ).properties(height=320, title=f"t = {snap['time_hours']:.1f} h, queue = {int(snap['queue'])}")
            placeholder.altair_chart(ch, width="stretch")
            time.sleep(0.25)
        st.success("Animation finished. Use the slider for any snapshot.")

    if ships is not None:
        st.subheader("Ship timeline")
        bars2 = alt.Chart(ships).mark_bar(opacity=0.75).encode(
            x=alt.X("berth_start_hours:Q", title="Simulated hour"),
            x2="berth_end_hours:Q",
            y=alt.Y("ship_id:O", title="Ship"),
            color=alt.Color("teu:Q", scale=alt.Scale(scheme="viridis"), title="TEU"),
            tooltip=["ship_id", "teu", "berth_start_hours", "berth_end_hours", "service_min"],
        ).properties(height=360)
        st.altair_chart(bars2, width="stretch")
        st.caption(
            "Bars show berth occupancy. The gap between arrival and berth start is "
            "waiting time; it widens when the quay is congested."
        )


PAGES = {
    "Overview": overview,
    "Truck fleet": truck_page,
    "Scenarios": scenario_page,
    "What-if": what_if,
    "Animation": animation_page,
}

page = st.sidebar.radio("Page", list(PAGES))
st.sidebar.markdown(
    "---\n"
    "Model: SimPy tandem line with blocking.\n\n"
    "Data: 12 real Alexandria ship records (2014).\n\n"
    "All parameters carry provenance tags in the report."
)
PAGES[page]()

