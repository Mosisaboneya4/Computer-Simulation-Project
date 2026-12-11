"""Input modeling utilities.

Interface goal (Phase 2 / Group 6 compatibility): fit(data) -> distribution + test report.

Notes:
- REAL-data fitting is only performed on the 12 Alexandria ship records (n=12 sizes, n=11 interarrivals).
- Goodness-of-fit tests have very low power at this sample size; reports must state this.
- Taranto triangular parameters are PUB-PARAM and must NOT be "fitted" by generating synthetic samples.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Callable

import numpy as np
from scipy import stats


@dataclass
class FitResult:
    name: str
    params: dict[str, float]
    aic: float
    ks_stat: float
    ks_pvalue: float
    ad_stat: float | None
    ad_critical_5pct: float | None
    chi2_stat: float | None
    chi2_pvalue: float | None
    chi2_bins: int | None
    notes: str = ""

    def to_row(self) -> dict[str, Any]:
        return asdict(self)


def _aic(loglik: float, k: int) -> float:
    return 2 * k - 2 * loglik


def _safe_loglik(dist: stats.rv_continuous, params: tuple[float, ...], data: np.ndarray) -> float:
    # Handle edge cases where pdf is 0.
    pdf = dist.pdf(data, *params[:-2], loc=params[-2], scale=params[-1])
    pdf = np.where(pdf > 0, pdf, 1e-300)
    return float(np.sum(np.log(pdf)))


def _chi_square(data: np.ndarray, dist: stats.rv_continuous, params: tuple[float, ...], bins: int = 4) -> tuple[float | None, float | None, int | None, str]:
    """Chi-square GOF. With small n we use few bins; result is indicative only."""
    n = len(data)
    if n < 8:
        return None, None, None, "chi-square skipped: n too small"
    bins = max(3, min(bins, n // 2))
    # Equiprobable bins from fitted distribution.
    quantiles = np.linspace(0, 1, bins + 1)
    edges = dist.ppf(quantiles, *params[:-2], loc=params[-2], scale=params[-1])
    # Ensure edges are strictly increasing.
    edges[0] = -np.inf
    edges[-1] = np.inf
    for i in range(1, len(edges) - 1):
        if not np.isfinite(edges[i]):
            return None, None, bins, "chi-square skipped: invalid bin edges"
        if edges[i] <= edges[i - 1]:
            edges[i] = np.nextafter(edges[i - 1], np.inf)
    observed, _ = np.histogram(data, bins=edges)
    expected = np.full(bins, n / bins)
    # scipy chi-square; ddof = number of estimated params
    k = len(params)
    ddof = k
    dof = bins - 1 - ddof
    if dof <= 0:
        # Report statistic but p-value not reliable/defined.
        chi2 = float(np.sum((observed - expected) ** 2 / expected))
        return chi2, None, bins, f"chi-square dof<=0 (bins={bins}, params={k}); p-value not reported"
    chi2 = float(np.sum((observed - expected) ** 2 / expected))
    p = float(stats.chi2.sf(chi2, dof))
    return chi2, p, bins, f"chi-square bins={bins}, dof={dof} (low power at n={n})"


def _ad_critical(dist_name: str, significance: float = 0.05) -> float | None:
    # scipy.stats.anderson returns critical values for specific distributions.
    # We handle common ones manually where available.
    # For norm/expon/logistic/gumbel/gumbel_l, anderson has tables.
    return None


def fit_continuous(
    data: list[float] | np.ndarray,
    candidate_names: list[str] | None = None,
    bins_for_chi2: int = 4,
) -> list[FitResult]:
    """Fit candidate distributions to 1D positive/real continuous data.

    candidate_names supported: exponential, erlang, gamma, weibull, lognormal, triangular, normal.
    """
    x = np.asarray(data, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) < 3:
        raise ValueError("Need at least 3 data points")
    if candidate_names is None:
        candidate_names = ["exponential", "erlang", "gamma", "weibull", "lognormal", "triangular"]

    results: list[FitResult] = []
    for name in candidate_names:
        try:
            res = _fit_one(name, x, bins_for_chi2=bins_for_chi2)
            results.append(res)
        except Exception as e:  # noqa: BLE001 - keep going for other candidates
            results.append(FitResult(
                name=name,
                params={},
                aic=float("inf"),
                ks_stat=float("nan"),
                ks_pvalue=float("nan"),
                ad_stat=None,
                ad_critical_5pct=None,
                chi2_stat=None,
                chi2_pvalue=None,
                chi2_bins=None,
                notes=f"fit failed: {e}",
            ))
    results.sort(key=lambda r: (np.isnan(r.aic), r.aic))
    return results


def _fit_one(name: str, x: np.ndarray, bins_for_chi2: int = 4) -> FitResult:
    n = len(x)
    notes_extra = []
    if name == "exponential":
        # Fix loc=0 for interarrival-like positive data.
        loc = 0.0
        scale = float(np.mean(x))
        params = (loc, scale)
        dist = stats.expon
        param_dict = {"loc_fixed": loc, "scale": scale}
        k = 1
    elif name == "erlang":
        # Erlang = gamma with integer shape. Fit gamma then round shape to nearest int >=1.
        a, loc, scale = stats.gamma.fit(x, floc=0)
        k_shape = max(1, int(round(a)))
        # Refit scale for fixed shape k: MLE scale = mean/k when loc=0
        scale = float(np.mean(x) / k_shape)
        loc = 0.0
        params = (k_shape, loc, scale)
        dist = stats.gamma
        param_dict = {"shape_k_integer": float(k_shape), "loc_fixed": loc, "scale": scale, "gamma_shape_before_rounding": float(a)}
        k = 2  # shape integer + scale
        notes_extra.append("Erlang is gamma with integer shape; shape rounded then scale re-estimated.")
    elif name == "gamma":
        a, loc, scale = stats.gamma.fit(x, floc=0)
        params = (a, loc, scale)
        dist = stats.gamma
        param_dict = {"shape_a": float(a), "loc_fixed": 0.0, "scale": float(scale)}
        k = 2
    elif name == "weibull":
        c, loc, scale = stats.weibull_min.fit(x, floc=0)
        params = (c, loc, scale)
        dist = stats.weibull_min
        param_dict = {"shape_c": float(c), "loc_fixed": 0.0, "scale": float(scale)}
        k = 2
    elif name == "lognormal":
        # scipy lognorm: shape=s (sigma), loc, scale=exp(mu)
        s, loc, scale = stats.lognorm.fit(x, floc=0)
        params = (s, loc, scale)
        dist = stats.lognorm
        param_dict = {"shape_s_sigma": float(s), "loc_fixed": 0.0, "scale_exp_mu": float(scale), "mu_log": float(np.log(scale))}
        k = 2
    elif name == "triangular":
        # Triangular is uncommon as a fit; use min/mode/max from data.
        a = float(np.min(x))
        c = float(np.max(x))
        # mode estimate: use midpoint of most frequent bin / or mean-based heuristic
        # Use sample mode via histogram
        hist, bin_edges = np.histogram(x, bins=min(5, max(3, n // 2)))
        modal_bin = int(np.argmax(hist))
        mode = float((bin_edges[modal_bin] + bin_edges[modal_bin + 1]) / 2)
        mode = min(max(mode, a + 1e-9), c - 1e-9) if c > a else a
        loc = a
        scale = c - a if c > a else 1.0
        c_param = (mode - loc) / scale if scale > 0 else 0.5
        c_param = min(max(c_param, 0.0), 1.0)
        params = (c_param, loc, scale)
        dist = stats.triang
        param_dict = {"c_mode_param": float(c_param), "loc_min": loc, "scale_max_minus_min": scale, "mode": mode, "min": a, "max": c}
        k = 3
        notes_extra.append("Triangular params taken from data min/max and histogram-mode (descriptive, not MLE).")
    elif name == "normal":
        mu, sigma = stats.norm.fit(x)
        params = (mu, sigma)
        dist = stats.norm
        param_dict = {"mu": float(mu), "sigma": float(sigma)}
        k = 2
        notes_extra.append("Normal can produce negative samples; use only as reference.")
    else:
        raise ValueError(f"Unsupported distribution: {name}")

    loglik = _safe_loglik(dist, params, x)
    aic = _aic(loglik, k)
    ks_stat, ks_p = stats.kstest(x, cdf=_scipy_name(name), args=params)
    chi2_stat, chi2_p, chi2_bins, chi2_note = _chi_square(x, dist, params, bins=bins_for_chi2)
    notes_extra.append(chi2_note)

    # Anderson-Darling via scipy.stats.anderson for supported cases (normal/expon/logistic/gumbel)
    ad_stat = None
    ad_crit5 = None
    if name == "exponential":
        # anderson requires standardized data for expon? use 'expon'
        try:
            ad = stats.anderson(x, dist="expon")
            ad_stat = float(ad.statistic)
            # critical values correspond to sig levels 15,10,5,2.5,1
            sig_levels = list(ad.significance_level)
            if 5.0 in sig_levels:
                ad_crit5 = float(ad.critical_values[sig_levels.index(5.0)])
        except Exception:
            pass
    elif name == "normal":
        try:
            ad = stats.anderson(x, dist="norm")
            ad_stat = float(ad.statistic)
            sig_levels = list(ad.significance_level)
            if 5.0 in sig_levels:
                ad_crit5 = float(ad.critical_values[sig_levels.index(5.0)])
        except Exception:
            pass
    else:
        notes_extra.append("Anderson-Darling critical value not available in scipy for this distribution; KS/chi-square/AIC reported.")

    notes_extra.append(f"n={n}; GOF tests have very low power at this sample size.")
    return FitResult(
        name=name,
        params=param_dict,
        aic=float(aic),
        ks_stat=float(ks_stat),
        ks_pvalue=float(ks_p),
        ad_stat=ad_stat,
        ad_critical_5pct=ad_crit5,
        chi2_stat=chi2_stat,
        chi2_pvalue=chi2_p,
        chi2_bins=chi2_bins,
        notes=" ".join(notes_extra),
    )


def _scipy_name(name: str) -> str:
    return {
        "exponential": "expon",
        "erlang": "gamma",
        "gamma": "gamma",
        "weibull": "weibull_min",
        "lognormal": "lognorm",
        "triangular": "triang",
        "normal": "norm",
    }[name]


def sample_distribution(name: str, params: dict[str, float], rng: np.random.Generator, size: int = 1) -> np.ndarray:
    """Generate variates from a fitted/selected distribution using a provided Generator (stream)."""
    if name == "exponential":
        scale = params.get("scale", 1.0)
        return rng.exponential(scale=scale, size=size)
    if name in ("erlang", "gamma"):
        shape = params.get("shape_k_integer", params.get("shape_a"))
        scale = params["scale"]
        return rng.gamma(shape=shape, scale=scale, size=size)
    if name == "weibull":
        c = params["shape_c"]
        scale = params["scale"]
        return scale * rng.weibull(c, size=size)
    if name == "lognormal":
        sigma = params["shape_s_sigma"]
        mu = params.get("mu_log", np.log(params["scale_exp_mu"]))
        return rng.lognormal(mean=mu, sigma=sigma, size=size)
    if name == "triangular":
        left = params["loc_min"]
        mode = params["mode"]
        right = params["loc_min"] + params["scale_max_minus_min"]
        return rng.triangular(left, mode, right, size=size)
    if name == "normal":
        return rng.normal(loc=params["mu"], scale=params["sigma"], size=size)
    raise ValueError(f"Unsupported distribution: {name}")


class RandomStreams:
    """Independent random streams per source, with CRN support.

    Usage:
        streams = RandomStreams(master_seed=42)
        ia = streams.stream("ship_interarrival")
        svc = streams.stream("qc_service")
        # CRN: reuse same master_seed across scenarios to keep streams aligned.
    """

    def __init__(self, master_seed: int):
        self.master_seed = int(master_seed)
        self._ss = np.random.SeedSequence(self.master_seed)
        self._names: dict[str, int] = {}
        self._generators: dict[str, np.random.Generator] = {}

    def stream(self, name: str) -> np.random.Generator:
        if name in self._generators:
            return self._generators[name]
        # Deterministic child seed per named stream.
        if name not in self._names:
            self._names[name] = len(self._names)
        child = np.random.SeedSequence([self.master_seed, self._names[name], _stable_hash(name)])
        gen = np.random.default_rng(child)
        self._generators[name] = gen
        return gen

    def reset(self) -> None:
        self._generators.clear()
        self._names.clear()
        self._ss = np.random.SeedSequence(self.master_seed)


def _stable_hash(name: str) -> int:
    # Small stable hash for stream naming (not Python's randomized hash()).
    h = 2166136261
    for ch in name:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return int(h)
