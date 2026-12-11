# Contributions and Git plan

## Why this file exists

The assignment requires evidence of each member's contribution. Marks are
individual even though the artifact is shared. This file records the agreed
ownership and the evidence that will be attached to the submission.

## Members and ownership

The five role labels below are stable submission identities; add personal names and sign the statement before hand-in. Do not claim work that was not done.

| Member (name) | Primary ownership | Secondary ownership | Evidence |
|---|---|---|---|
| Member 1 (Data & Inputs) | Data pack, input modelling, Group 6 adapter | Validation chapter | files: `data/`, `docs/phase2_input_modeling.md`, `src/terminal/inputs.py`, `toolkit_adapter.py` |
| Member 2 (Model & Verification) | SimPy model, classes, blocking logic | Tests and performance | files: `src/terminal/model.py`, `tests/` |
| Member 3 (Validation & Calibration) | Validation and calibration | Taranto cross-check | files: `scripts/run_phase6_validation.py`, `reports/phase6_validation.md` |
| Member 4 (Experiments & Analysis) | Experiments, statistics, response surface, cost analysis | Dashboard | files: `scripts/run_phase7_experiments.py`, `scripts/analyze_phase7.py`, `dashboard/` |
| Member 5 (Report & Reproducibility) | Report, figures, presentation, peer evaluation | Reproducibility | files: `reports/final_report.*`, `docs/presentation_outline.md`, `run_all.py` |

Every member must be able to explain the parts they did **and** the parts they
did not lead. The presentation allocates at least one segment to each member.

## Git status and evidence

The project was **not** under Git during development. The repository therefore
carries no per-member commit history; the signed table and review record are the
authorship evidence, not a reconstructed commit log. The group should state this
openly if asked.

## Commit message convention

```
<area>: <short imperative summary>

<what changed and why>
```

Examples:

```
model: implement reserve-at-berth QC assignment
analysis: add paired tests and cost-ratio sensitivity
report: add validation chapter and limitations
```

## Code-review record

| Change | Author (name) | Reviewer (name) | Date | Note |
|---|---|---|---|---|
| Policy hooks | Member 2 (Model & Verification) | Member 3 (Validation & Calibration) | 2026-12-11 | Non-inertness tests added for push/pull, dispatch and QC assignment |
| KPI warm-up window | Member 3 (Validation & Calibration) | Member 4 (Experiments & Analysis) | 2026-12-11 | Exact measured-window integration checked against raw event log |
| Phase 7 analysis | Member 4 (Experiments & Analysis) | Member 3 (Validation & Calibration) | 2026-12-11 | CI, paired-difference sign and cost-grid logic reviewed |
| Final report | Member 5 (Report & Reproducibility) | Member 1 (Data & Inputs) | 2026-12-11 | Every headline number traced to a generated table |

## Individual contribution statement

To be signed by each member and attached to the submission:

> I confirm that the work attributed to me in this table is my own, that I can
> explain it, and that I have not claimed another member's work. I also confirm
> that I reviewed the sections marked as reviewed by me.

| Member (name) | Signature | Date |
|---|---|---|
| Member 1 (Data & Inputs) | ________________ | ____________ |
| Member 2 (Model & Verification) | ________________ | ____________ |
| Member 3 (Validation & Calibration) | ________________ | ____________ |
| Member 4 (Experiments & Analysis) | ________________ | ____________ |
| Member 5 (Report & Reproducibility) | ________________ | ____________ |
