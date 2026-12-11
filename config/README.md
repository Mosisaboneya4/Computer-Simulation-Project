# Configuration

`src/terminal/config.py` is the single source of truth for model parameters.
This folder holds human-readable presets and the scenario catalogue:

| File | Purpose |
|---|---|
| `scenarios.yaml` | Phase 7 core/extended design: sweep ranges, policy variants, SLA and cost ratios |
| `baseline.yaml` | Snapshot of the baseline configuration (generated) |

## Provenance tags

Every parameter group is tagged:

- **REAL** — observed in the supplied 2014 Alexandria ship log.
- **PUB-PARAM** — published parameter for the modelled terminal.
- **PUB-SIM** — simulation output range reported in the literature.
- **BORROWED** — transferred from another terminal (Taranto) and labelled.
- **ASSUMED** — no source; sensitivity-tested.
- **CALIBRATION** — scalar fitted to observed aggregate behaviour.
- **DERIVED** — arithmetic from the above.

Never relabel an ASSUMED or CALIBRATION value as REAL. The final report repeats
the tags for every headline parameter.

## Generating the baseline snapshot

```bash
python scripts/dump_config.py
```

This writes `config/baseline.yaml` and `config/taranto_verification.yaml` without
hand-editing either file.
