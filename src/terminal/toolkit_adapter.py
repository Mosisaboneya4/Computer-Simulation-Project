"""Thin adapter to the Group 6 calibration / analysis toolkit.

Contract (agreed cross-group interface)
---------------------------------------
The Group 6 package is expected to expose, at minimum::

    fit_distributions(data, candidates=...)          -> list[FitResult]
    goodness_of_fit(data, distribution, params)      -> GoFResult
    welch_warmup(series, max_lag=...)                -> int
    batch_means_ci(series, batch_size=...)           -> (mean, low, high)
    paired_t_test(a, b)                              -> TTestResult
    replication_count(sigma, delta, alpha, power)    -> int

If the package is not installed, this module falls back to the local
implementation and sets ``GROUP6_AVAILABLE = False``.  The fallback is
TEMPORARY and must be replaced by the Group 6 release for the final run.
Every result produced by the fallback is marked in
``reports/toolkit_status.json`` by the scripts that use it.

Do not edit the fallback to make results look better: it is a stand-in for
the shared toolkit, not a second source of truth.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Sequence

import numpy as np
from scipy import stats

try:  # pragma: no cover - exercised only when the Group 6 package exists
    import group6_toolkit as _g6  # type: ignore
    GROUP6_AVAILABLE = True
    GROUP6_VERSION = getattr(_g6, "__version__", "unknown")
except Exception:  # noqa: BLE001 - any import problem means "not installed"
    _g6 = None
    GROUP6_AVAILABLE = False
    GROUP6_VERSION = "not-installed"


TEMPORARY_FALLBACK = not GROUP6_AVAILABLE


@dataclass
class TTestResult:
    statistic: float
    pvalue: float
    n: int
    mean_a: float
    mean_b: float
    mean_difference: float
    ci95_low: float
    ci95_high: float


def backend_name() -> str:
    if GROUP6_AVAILABLE:
        return f"group6_toolkit {GROUP6_VERSION}"
    return "TEMPORARY local fallback (Group 6 toolkit not installed)"


def fit_continuous(data: Sequence[float], candidate_names: list[str] | None = None,
                   bins_for_chi2: int = 4):
    """Fit candidate distributions and return fit + GoF records.

    Group 6 signature is intentionally permissive; the local fallback returns
    the same ``FitResult`` objects used by the rest of this project.
    """
    if GROUP6_AVAILABLE:
        fn = getattr(_g6, "fit_distributions", None) or getattr(_g6, "fit_continuous", None)
        if fn is not None:
            return fn(list(data), candidates=candidate_names, bins_for_chi2=bins_for_chi2)
    from .inputs import fit_continuous as local_fit
    return local_fit(data, candidate_names=candidate_names, bins_for_chi2=bins_for_chi2)


def mean_ci(values: Iterable[float], confidence: float = 0.95) -> tuple[float, float, float, int]:
    arr = np.asarray(list(values), dtype=float)
    arr = arr[np.isfinite(arr)]
    n = len(arr)
    if n == 0:
        return float("nan"), float("nan"), float("nan"), 0
    mean = float(arr.mean())
    if n < 2:
        return mean, mean, mean, n
    sem = float(stats.sem(arr))
    if sem <= 0.0:
        return mean, mean, mean, n
    alpha = 1.0 - confidence
    half = float(stats.t.ppf(1.0 - alpha / 2.0, n - 1) * sem)
    return mean, mean - half, mean + half, n


def paired_t_test(a: Sequence[float], b: Sequence[float]) -> TTestResult:
    """Paired t-test, assuming common random numbers by replication index."""
    x = np.asarray(list(a), dtype=float)
    y = np.asarray(list(b), dtype=float)
    if x.shape != y.shape:
        raise ValueError("paired_t_test requires equal-length samples")
    mask = np.isfinite(x) & np.isfinite(y)
    x, y = x[mask], y[mask]
    n = len(x)
    if n < 2:
        return TTestResult(float("nan"), float("nan"), n,
                           float(x.mean()) if n else float("nan"),
                           float(y.mean()) if n else float("nan"),
                           float("nan"), float("nan"), float("nan"))
    result = stats.ttest_rel(x, y)
    diff = x - y
    mean_diff = float(diff.mean())
    sem = float(stats.sem(diff)) if n > 1 else 0.0
    half = float(stats.t.ppf(0.975, n - 1) * sem) if sem > 0 else 0.0
    return TTestResult(
        statistic=float(result.statistic),
        pvalue=float(result.pvalue),
        n=n,
        mean_a=float(x.mean()),
        mean_b=float(y.mean()),
        mean_difference=mean_diff,
        ci95_low=mean_diff - half,
        ci95_high=mean_diff + half,
    )


def batch_means_ci(series: Sequence[float], batch_size: int | None = None,
                   confidence: float = 0.95) -> tuple[float, float, float, int]:
    """Batch-means confidence interval for a dependent replication series.

    If ``batch_size`` is None, the rule-of-thumb ``floor(sqrt(n))`` is used.
    Returns (grand_mean, low, high, n_batches).
    """
    arr = np.asarray(list(series), dtype=float)
    arr = arr[np.isfinite(arr)]
    n = len(arr)
    if n == 0:
        return float("nan"), float("nan"), float("nan"), 0
    if batch_size is None:
        batch_size = max(2, int(np.sqrt(n)))
    batch_size = max(1, int(batch_size))
    n_batches = n // batch_size
    if n_batches < 2:
        mean, low, high, _ = mean_ci(arr, confidence)
        return mean, low, high, 1
    trimmed = arr[: n_batches * batch_size].reshape(n_batches, batch_size)
    means = trimmed.mean(axis=1)
    return mean_ci(means, confidence)[0], mean_ci(means, confidence)[1], mean_ci(means, confidence)[2], n_batches


def welch_warmup(series: Sequence[float], max_lag: int = 100,
                 window: int = 20) -> int:
    """Simple Welch moving-average warm-up detector.

    Returns the index (0-based) at which the moving average enters the
    steady-state band defined by the second half of the series.  The result is
    deliberately conservative: if the series is shorter than 4 windows, 0 is
    returned and the caller records "not detectable".
    """
    arr = np.asarray(list(series), dtype=float)
    arr = arr[np.isfinite(arr)]
    n = len(arr)
    if n < 4 * window:
        return 0
    kernel = np.ones(window) / window
    smooth = np.convolve(arr, kernel, mode="valid")
    tail = smooth[len(smooth) // 2:]
    centre = float(np.median(tail))
    mad = float(np.median(np.abs(tail - centre))) or float(np.std(tail)) or 1e-9
    band = 3.0 * mad
    for i, value in enumerate(smooth):
        if abs(value - centre) <= band:
            # require the next window to stay inside as well
            nxt = smooth[i + 1:i + 1 + window]
            if len(nxt) == 0 or np.all(np.abs(nxt - centre) <= band):
                return int(i)
        if i >= max_lag:
            break
    return 0


def replication_count(sigma: float, delta: float, alpha: float = 0.05,
                      power: float = 0.80) -> int:
    """Approximate number of replications for a two-sided CI half-width delta."""
    if sigma <= 0 or delta <= 0:
        raise ValueError("sigma and delta must be positive")
    z_alpha = float(stats.norm.ppf(1.0 - alpha / 2.0))
    z_beta = float(stats.norm.ppf(power))
    n = ((z_alpha + z_beta) * sigma / delta) ** 2
    return max(2, int(np.ceil(n)))


def anderson_darling_statistic(data: Sequence[float], cdf) -> float:
    """Anderson-Darling A^2 for a fully specified continuous CDF."""
    x = np.sort(np.asarray(list(data), dtype=float))
    n = len(x)
    if n < 2:
        return float("nan")
    p = np.clip(np.asarray([cdf(v) for v in x], dtype=float), 1e-12, 1 - 1e-12)
    i = np.arange(1, n + 1)
    a2 = -n - float(np.sum((2 * i - 1) * (np.log(p) + np.log(1 - p[::-1]))) / n)
    return a2


def anderson_darling_bootstrap_pvalue(data: Sequence[float], cdf, sampler,
                                      n_boot: int = 200, seed: int = 12345) -> float:
    """Parametric-bootstrap p-value for A^2 when parameters are estimated.

    ``sampler(size, rng)`` must draw from the fitted distribution.
    """
    x = np.asarray(list(data), dtype=float)
    observed = anderson_darling_statistic(x, cdf)
    if not np.isfinite(observed):
        return float("nan")
    rng = np.random.default_rng(seed)
    count = 0
    for _ in range(n_boot):
        sample = sampler(len(x), rng)
        stat = anderson_darling_statistic(sample, cdf)
        if stat >= observed:
            count += 1
    return float((count + 1) / (n_boot + 1))


def toolkit_status() -> dict[str, Any]:
    return {
        "group6_available": GROUP6_AVAILABLE,
        "group6_version": GROUP6_VERSION,
        "temporary_fallback": TEMPORARY_FALLBACK,
        "backend": backend_name(),
        "interface": [
            "fit_continuous", "mean_ci", "paired_t_test", "batch_means_ci",
            "welch_warmup", "replication_count", "anderson_darling_statistic",
        ],
    }
