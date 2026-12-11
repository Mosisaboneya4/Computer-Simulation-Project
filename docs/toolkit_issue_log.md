# Group 6 toolkit issue log

This file is the local audit trail. It is **not** a substitute for filing on the
Group 6 tracker.

## LOCAL-G6-001 - adapter contract and missing release

- Status: **OPEN - external filing pending**
- Opened: 2026-12-11
- Component: Group 6 distribution-fitting / statistics toolkit
- Severity: blocking for the "use Group 6 toolkit" requirement
- External issue URL/ID: **not yet assigned** (no tracker access from this
  environment)

### Summary

The Group 2 simulation needs the Group 6 toolkit to fit input distributions
(interarrival time, ship size, discharge ratio) and to provide the shared
confidence-interval / paired-test helpers. No importable `group6_toolkit`
package is present in the environment, and the toolkit's repository URL and
issue tracker were not supplied. A local, clearly marked TEMPORARY fallback is
used so the project remains reproducible. The submission discloses this
substitution; the fallback was not replaced because no release or tracker was
available.

### Expected interface

```python
fit_distributions(data, candidates=[...]) -> list[FitResult]
goodness_of_fit(data, distribution, params) -> GoFResult
batch_means_ci(series, batch_size=None) -> (mean, low, high)
welch_warmup(series, ...) -> int
paired_t_test(a, b) -> TTestResult
replication_count(sigma, delta, alpha=0.05, power=0.80) -> int
```

### Actual behaviour

- Import fails: `ModuleNotFoundError: group6_toolkit`.
- `terminal.toolkit_adapter.GROUP6_AVAILABLE` is `False`.
- `reports/toolkit_status.json` records `temporary_fallback: true`.

### Requested resolution

1. Publish the installable package (wheel or Git URL + pinned tag).
2. Confirm the function names/signatures above or publish the real contract.
3. Provide the tracker URL so `LOCAL-G6-001` can be replaced by the external
   issue number in the Week 8 rating form.

### Local workaround

`src/terminal/toolkit_adapter.py` routes to the local implementation in
`src/terminal/inputs.py` and `scipy.stats`. All report output carries the
fallback status. No fitted parameter was changed to compensate for the missing
toolkit.
