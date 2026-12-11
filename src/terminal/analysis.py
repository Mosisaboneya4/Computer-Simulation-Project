"""Statistical analysis helpers used by validation, experiments and the report.

All functions route through :mod:`terminal.toolkit_adapter` so the Group 6
toolkit can replace the temporary fallback without changing call sites.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

import numpy as np
import pandas as pd
from scipy import stats

from .toolkit_adapter import (
    TTestResult,
    batch_means_ci,
    mean_ci,
    paired_t_test,
    replication_count,
    welch_warmup,
)


@dataclass
class ResponseSurface:
    coefficients: pd.Series
    r_squared: float
    adj_r_squared: float
    model_summary: str
    prediction: pd.DataFrame


def summarize_replications(df: pd.DataFrame, metric_columns: Sequence[str],
                           group_columns: Sequence[str] = ("scenario", "gap_setting")) -> pd.DataFrame:
    """Mean and 95% CI for every metric, grouped by scenario."""
    rows: list[dict] = []
    for key, sub in df.groupby(list(group_columns), sort=False):
        if not isinstance(key, tuple):
            key = (key,)
        row: dict[str, object] = {col: val for col, val in zip(group_columns, key)}
        row["replications"] = int(len(sub))
        for column in metric_columns:
            mean, low, high, n = mean_ci(sub[column])
            row[f"{column}_mean"] = mean
            row[f"{column}_ci95_low"] = low
            row[f"{column}_ci95_high"] = high
        rows.append(row)
    return pd.DataFrame(rows)


def paired_comparison(df: pd.DataFrame, scenario_a: str, scenario_b: str,
                      metric: str, gap_setting: str | None = None) -> TTestResult:
    """Paired t-test between two scenarios using replication as the pairing key."""
    a = df[df["scenario"] == scenario_a]
    b = df[df["scenario"] == scenario_b]
    if gap_setting is not None:
        a = a[a["gap_setting"] == gap_setting]
        b = b[b["gap_setting"] == gap_setting]
    merged = a[["replication", metric]].merge(
        b[["replication", metric]], on="replication", suffixes=("_a", "_b")
    )
    return paired_t_test(merged[f"{metric}_a"], merged[f"{metric}_b"])


def batch_means(series: Iterable[float], batch_size: int | None = None) -> tuple[float, float, float, int]:
    return batch_means_ci(series, batch_size=batch_size)


def detect_warmup(series: Iterable[float], window: int = 20) -> int:
    return welch_warmup(series, window=window)


def required_replications(pilot_sd: float, target_half_width: float,
                          alpha: float = 0.05, power: float = 0.80) -> int:
    return replication_count(pilot_sd, target_half_width, alpha=alpha, power=power)


def fit_response_surface(df: pd.DataFrame, response: str,
                         factors: Sequence[str] = ("trucks", "qcs")) -> ResponseSurface:
    """OLS response surface with linear and quadratic terms.

    The caller supplies one row per design point (normally the scenario mean).
    """
    import statsmodels.api as sm

    frame = df.dropna(subset=[response, *factors]).copy()
    X = pd.DataFrame(index=frame.index)
    for factor in factors:
        values = frame[factor].astype(float)
        X[factor] = values
        X[f"{factor}_sq"] = values ** 2
    for i, first in enumerate(factors):
        for second in factors[i + 1:]:
            X[f"{first}_x_{second}"] = frame[first].astype(float) * frame[second].astype(float)
    X = sm.add_constant(X, has_constant="add")
    model = sm.OLS(frame[response].astype(float), X).fit()
    return ResponseSurface(
        coefficients=model.params,
        r_squared=float(model.rsquared),
        adj_r_squared=float(model.rsquared_adj),
        model_summary=str(model.summary()),
        prediction=pd.DataFrame({"fitted": model.fittedvalues, "residual": model.resid}),
    )


def cost_table(summary: pd.DataFrame, truck_counts: Sequence[int],
               qc_counts: Sequence[int], truck_cost: float, qc_cost: float,
               yc_cost: float = 0.0, yc_count: int = 8,
               service_sla_min: float = 1040.7,
               throughput_sla_teu_week: float = 8577.9) -> pd.DataFrame:
    """Normalised weekly cost with service/throughput constraints.

    Cost = truck_cost * N_trucks + qc_cost * N_qc + yc_cost * N_yc.
    A configuration is ``feasible`` when its mean service time is at or below
    the service SLA and its mean throughput is at or above the throughput SLA.
    """
    rows: list[dict] = []
    for trucks in truck_counts:
        for qcs in qc_counts:
            sub = summary[
                (summary["scenario"].str.startswith(f"S6_grid_t{trucks}_q{qcs}", na=False))
            ]
            if sub.empty:
                continue
            row = sub.iloc[0]
            service = float(row["mean_ship_service_time_min_mean"])
            throughput = float(row["throughput_teu_per_week_mean"])
            cost = truck_cost * trucks + qc_cost * qcs + yc_cost * yc_count
            rows.append({
                "trucks": trucks,
                "qcs": qcs,
                "cost_per_week": cost,
                "mean_service_min": service,
                "throughput_teu_week": throughput,
                "service_ok": service <= service_sla_min,
                "throughput_ok": throughput >= throughput_sla_teu_week,
                "feasible": (service <= service_sla_min) and
                            (throughput >= throughput_sla_teu_week),
            })
    out = pd.DataFrame(rows)
    if not out.empty:
        out = out.sort_values(["feasible", "cost_per_week"], ascending=[False, True])
    return out


def break_even_ratio(trucks_base: int, qcs_base: int,
                     trucks_alt: int, qcs_alt: int) -> float | None:
    """QC:truck weekly cost ratio at which two configurations cost the same.

    Cost is normalised to one truck per week, so
    ``cost = trucks + ratio * qcs``.  The two configurations have equal cost
    when ``ratio = (trucks_alt - trucks_base) / (qcs_base - qcs_alt)``.

    Returns ``None`` when the QC counts are equal or the break-even ratio is
    non-positive (one configuration dominates on both resources).
    """
    if qcs_base == qcs_alt:
        return None
    ratio = (trucks_alt - trucks_base) / (qcs_base - qcs_alt)
    return float(ratio) if ratio > 0 else None
