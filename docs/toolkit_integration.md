# Group 6 toolkit integration

## Purpose

The assignment requires the input distributions to be fitted with the Group 6
toolkit, with a thin adapter if the toolkit is not available. This project
therefore has exactly one integration seam:

- `src/terminal/toolkit_adapter.py` - the adapter.
- `src/terminal/inputs.py` - Phase 2 fitting, which still has its own local
  implementation used by the adapter fallback.
- `src/terminal/analysis.py` - confidence intervals, paired tests, warm-up and
  response-surface helpers; all statistical entry points route through the
  adapter.

## Contract expected from Group 6

The adapter looks for a package named `group6_toolkit` exposing any of:

| Function | Used for |
|---|---|
| `fit_distributions(data, candidates=...)` or `fit_continuous(...)` | Phase 2 candidate fitting |
| `goodness_of_fit(data, distribution, params)` | KS / chi-square / AD |
| `batch_means_ci(series, batch_size=...)` | dependent-output CI |
| `welch_warmup(series, ...)` | warm-up truncation |
| `paired_t_test(a, b)` | scenario comparison |
| `replication_count(sigma, delta, alpha, power)` | replication planning |

If the names differ, only `toolkit_adapter.py` needs to change; no model or
report code calls the toolkit directly.

## Current status

```
group6_available : False
backend          : TEMPORARY local fallback
```

The fallback is **clearly marked TEMPORARY** in the module and in every
`reports/toolkit_status.json` written by the pipeline. It implements the same
numerical operations with NumPy/SciPy so the project is reproducible while the
shared toolkit is unavailable.

This is an honesty constraint, not a claim that the Group 6 toolkit was used.
The final report must repeat this status.

## If the toolkit becomes available

The Group 6 tracker was not supplied and no importable package was present in
this environment, so the submission proceeds with the disclosed fallback. If the
toolkit is released later:

1. Install the Group 6 release (or vendor its importable package) and confirm
   `python -c "from terminal.toolkit_adapter import GROUP6_AVAILABLE; print(GROUP6_AVAILABLE)"`
   prints `True`.
2. Re-run `python run_all.py` so `reports/toolkit_status.json` records the real
   backend version.
3. File the issue described in `docs/toolkit_issue_log.md` on the Group 6
   tracker and replace `LOCAL-G6-001` with the real issue URL/ID.

The submitted results do **not** claim that this replacement happened; the
fallback status is written to `reports/toolkit_status.json` and repeated in the
report.

## Why an adapter instead of a fork

Forking the toolkit would make our results depend on an unversioned copy and
would hide interface drift. The adapter fails loudly: `GROUP6_AVAILABLE` is
reported in the validation summary and in the final report, so a reader can
tell whether the shared toolkit or the fallback produced a number.
