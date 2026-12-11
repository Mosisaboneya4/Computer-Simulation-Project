# Submission checklist and rubric map

This is an internal audit sheet, not a substitute for the report. It maps each
assignment requirement to the artifact that satisfies it and records the honest
status of items that could not be completed in this environment.

## Core deliverables

| Requirement | Artifact | Status |
|---|---|---|
| SimPy tandem-line model with explicit blocking | `src/terminal/model.py`; `docs/diagrams/tandem_blocking.png` | Done |
| Ship -> berth -> QC -> truck -> yard crane flow | `model.py`; report §2, §4 | Done |
| Decision variables: trucks, cranes, assignment | `config.py`; S2/S3/S6 experiments | Done |
| Public data only; provenance tags | `data/raw/`; `docs/data_sources.md`; report §3 | Done |
| Two claims tested | S4/S7 (speed); S3/S5/S7 (integration); report §7-8 | Done |
| Four measured weeks, 30 replications | `run_phase7_experiments.py`; 630 core runs | Done (core run) |
| Warm-up handled and documented | fixed one-week deletion plus exact-window KPI integration; report §4.4/§9 | Done |
| 95% CIs and paired t-tests | `reports/tables/phase7_paired_tests.csv`; report §7 | Done |
| Regression / response surface | `phase7_response_surface_*`; report §7 | Done (sparse core grid; labelled) |
| Cost/optimisation analysis | `phase7_cost_grid.csv`, `phase7_cost_ratio_sensitivity.csv`, `phase7_knee.csv` | Done (normalised costs) |
| Three or more what-if scenarios | S2, S3, S4, S5, S6, S7; report §8 | Done |
| Six or more plots | `reports/figures/phase7_*.png` (7) plus validation/input figures | Done |
| KPI tables with uncertainty | `reports/tables/phase7_full_kpi_summary.csv`; report tables | Done |
| Reproducible one-command pipeline | `python run_all.py`; `requirements.txt`; README | Done |
| GitHub-ready repository | `git init` + final commit; README/requirements | **Not done yet** (repo not initialised; do a single honest initial commit, no fabricated per-member history) |
| Streamlit dashboard/animation | `dashboard/app.py`; five pages | Done |
| Final 15-20 page report | `reports/final_report.md` / `.html` / `.pdf` | Done (19 pages) |
| Presentation materials | `docs/presentation_outline.md`; `reports/presentation.html` | Done (8 slides + notes) |
| Peer evaluation form | `docs/peer_evaluation.md` | Done (blank, for signatures) |
| Per-member contribution evidence | `docs/contributions.md` | Plan and signature table; Git history is not back-dated |
| Group 6 toolkit used or fallback disclosed | `src/terminal/toolkit_adapter.py`; `docs/toolkit_integration.md`; `docs/toolkit_issue_log.md` | Fallback, clearly marked |

## Report's nine required items

| # | Item | Report section |
|---|---|---|
| 1 | Problem, context and objectives | §1 |
| 2 | System description and conceptual model | §2 |
| 3 | Data, input modelling and provenance | §3 |
| 4 | Model implementation and verification | §4 |
| 5 | Validation and calibration | §5 |
| 6 | Experimental design | §6 |
| 7 | Results and statistical analysis | §7 |
| 8 | What-if scenarios and recommendation | §8 |
| 9 | Limitations, integrity and conclusions | §9 |

## Known gaps to state, not hide

- **Group 6 toolkit:** not installed. `GROUP6_AVAILABLE = False`; the adapter is a
  temporary local fallback. The only issue record is `LOCAL-G6-001`. No external
  issue was filed because no tracker was supplied; do not claim one exists.
- **Git history:** the project was not a Git repository during development. The
  final repository can be initialised honestly, but per-member history cannot be
  reconstructed without fabrication. Use the signed contribution table.
- **Calibration:** gap 1.9 min/move matches aggregate mean time but pushes QC
  utilisation above the published 38-41% band and net moves below 24-32/h. This
  is a mechanistic warning, not a hidden pass.
- **Sparse core design:** the submitted 21-scenario design runs on a 2-core
  machine. The response surface and predicted optima are indicative; the
  observed design points are the primary evidence. `--extended` adds the fuller
  grid, speed doses, distance/arrival sensitivities and gap-0 robustness check.
- **Data limits:** 12 ships in one week; fitted distributions are descriptive,
  not a population model. No Alexandria crane-assignment, GPS, yard-service or
  cost data.
- **Costs:** normalised ratios only; the recommendation is conditional and
  break-even based, not a capital-cost quote.
- **Member names:** placeholders `Member A`-`E` must be replaced before
  submission.

## Reproduce

```bash
pip install -r requirements.txt
python run_all.py                 # full core pipeline
python run_all.py --skip-experiments
python run_all.py --no-dashboard     # skip automatic GUI start
streamlit run dashboard/app.py      # dashboard alone
```

`run_all.py` writes all tables, figures and both report formats under
`reports/`. Phase 7 supports `--resume` for interrupted runs.
