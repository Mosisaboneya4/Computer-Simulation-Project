# Data directory

This folder holds the data used by the Container Terminal Simulation project (Group 2).

## Layout

- `raw/` — source files as received/extracted. **Do not hand-edit.**
  - `alexandria_ships_2014.csv` — 12 real ship visits at Alexandria Container Terminal, 2014-03-03 to 2014-03-11. Extracted from [ALX-1] Table II as transcribed in the data pack. Status: REAL (with one inferred field: ship 1 end time; see `processed/alexandria_verification.md`).
  - `container_terminal_data_pack.md` — consolidated data pack provided to the project; primary parameter source. Contains extracted numerical facts and status tags.
  - `file1_said_solving_container_terminals.pdf` — Said, Mahmoud & El-Horbaty, "Solving Container Terminals Problems Using Computer-Based Modeling" (Ain Shams University). Local copy for study.
  - `file2_said_storage_space_allocation.pdf` — Said & El-Horbaty, "A Simulation Modeling Approach for Optimization of Storage Space Allocation in Container Terminal" (Ain Shams University). Local copy for study.
  - `file3_maione_2008_taranto.pdf` — Maione (2008), ICINCO/SciTePress. Local copy for study.
- `processed/` — derived/cleaned files produced by code or documented manual steps.
  - `alexandria_ships_2014_clean.csv` — same as raw plus `ship1_end_inferred` flag.
  - `alexandria_verification.md` — checks confirming TEU identity, totals, timestamps, interarrivals, occupancy proxy.

## Licences / copyright / citation notes

- **PDFs are copyrighted by their publishers/authors.** They are included here as local reference copies for coursework. The project cites extracted numerical facts/parameters; it does not reproduce the papers' text, figures, or tables beyond what is needed for scholarly citation.
- **Maione (2008):** © SciTePress / INSTICC (ICINCO 2008). DOI: 10.5220/0001499801710176. Use limited to citation of published parameters/results.
- **Said & El-Horbaty (storage space allocation) and Said, Mahmoud & El-Horbaty (solving container terminals problems):** Ain Shams University authors; exact venue/year/DOI not fully visible in the local PDF metadata (metadata shows creation 2014/2015). Treat as copyrighted academic papers; cite the authors and title; confirm full venue from the PDF front matter when writing the final report.
- **Alexandria ship-visit data:** extracted factual operational records reported in [ALX-1] Table II (12 ships, 3-11 March 2014, Alexandria Container Terminal, www.alexcont.com cited by the papers). Used for academic validation.
- **Data pack (`container_terminal_data_pack.md`):** project-provided compilation; cites original sources per entry.

## Rules

- Every parameter used in the model must be traceable to `data_sources.md` with a status tag (REAL / PUB-SIM / PUB-PARAM / DERIVED / ASSUMED / MISSING).
- Do not add values from memory. Missing values are recorded as MISSING and escalated for a decision.
- Generated/synthetic samples must never be presented as "fitted to real data".
