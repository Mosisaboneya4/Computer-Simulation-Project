# Presentation outline - 12 minutes + 5 minutes Q&A

**Format:** 8 slides in the required order, every member speaks, ~2-minute live
demo. Times are targets; the chair keeps a visible timer. The generated deck is
`reports/presentation.html` (press `n` for speaker notes, arrow keys to advance,
print landscape to PDF).

| # | Slide | Content | Speaker (name) | Time |
|---|---|---|---|---|
| 1 | Problem and context | Alexandria terminal, tandem line, decision (trucks, cranes, assignment), the two claims under test | Member 1 (Data & Inputs) | 1:00 |
| 2 | System and data | Layout, resources, 12 real ship records, provenance tags REAL/PUB-PARAM/PUB-SIM/ASSUMED/BORROWED/CALIBRATION | Member 1 (Data & Inputs) | 1:00 |
| 3 | Conceptual model | Event graph, entities, queues, explicit blocking, assumptions and data gaps | Member 2 (Model & Verification) | 1:15 |
| 4 | Input modelling | Fitted distributions, low power at n=12, Group 6 adapter status and fallback | Member 2 (Model & Verification) | 1:15 |
| 5 | Implementation and verification | SimPy resources, policies, KPI window, tests, conservation and reproducibility | Member 3 (Validation & Calibration) | 1:15 |
| 6 | Validation | Calibration on ships 1-6, holdout 7-12, +/-10% band, QC busy-time warning, Taranto cross-check | Member 3 (Validation & Calibration) | 1:45 |
| 7 | Experiments and results | 30 reps, CRN, 95% CIs, truck knee, speed, crane assignment, dispatch, cost frontier, recommendation | Member 4 (Experiments & Analysis) | 2:15 |
| 8 | Demo, limitations and conclusion | 2-minute dashboard/animation, what the model does not support, next steps, questions | Member 5 (Report & Reproducibility) | 0:15 + demo 2:00 |

Total planned time: **12:00**, including the 2-minute live demo. The chair cuts
slide 7 first if the run is late; the demo and validation warning are protected.

## Demo script (2 minutes)

1. Open the dashboard **Overview**: baseline KPI cards and the validation table.
2. Switch to **Truck fleet**: show the S2 curve, the CI band and the knee.
3. Switch to **Scenarios**: show the dedicated-QC and FIFO/pull comparisons with
   paired differences.
4. Switch to **Animation**: press play for 10-15 seconds and point out the
   queue/berth/QC states.
5. Close on **What-if**: run one single replication with the recommended fleet
   and say clearly that this is illustrative, not a confidence interval.

## Q&A preparation

Likely questions and the member who answers first (fill names):

- Why SimPy rather than a custom next-event simulator? - Member 2 (Model & Verification)
- Why is the calibrated gap 1.9 min/move, and is that cheating? - Member 3 (Validation & Calibration)
- Why does throughput not rise with faster trucks? - Member 4 (Experiments & Analysis)
- What happens if the cost ratio is different? - Member 4 (Experiments & Analysis)
- How do you know the policies are real and not placeholders? - Member 2 (Model & Verification)
- What are the biggest threats to validity? - Member 5 (Report & Reproducibility)
- How was Group 6 toolkit used? - Member 1 (Data & Inputs)
- How do we reproduce the results? - Member 5 (Report & Reproducibility)

## Rehearsal checklist

- [ ] Full run-through under 12 minutes with the timer visible.
- [ ] Every member speaks for at least 60 seconds.
- [ ] Demo works offline, with a recorded fallback video/screenshot.
- [ ] Numbers on slides match `reports/final_report.md`.
- [ ] Backup slides: parameter table, event graph, test list, cost sensitivity.
- [ ] One person is responsible for advancing slides, one for the timer.
