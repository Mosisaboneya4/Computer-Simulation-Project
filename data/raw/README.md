# Raw data and licence notes

| File | What it is | Licence / handling |
|---|---|---|
| `alexandria_ships_2014.csv` | Twelve Alexandria ship records compiled from the course data pack (arrival/operation times, length, TEU, discharge/load counts). No personal data. | Course-provided data pack; use for this assignment. Do not re-license as open data. |
| `container_terminal_data_pack.md` | Consolidated extraction and citation notes supplied with the course data pack. | Course-provided; quotations remain attributed to the original papers. |
| `file1_said_solving_container_terminals.pdf` | Published Alexandria paper used for terminal parameters and PUB-SIM ranges. | Publisher copyright. Kept locally for verification; **not redistributed** in the Git repository (see `.gitignore`). |
| `file2_said_storage_space_allocation.pdf` | Published Alexandria paper used for yard/terminal context. | Publisher copyright. Local verification only; not redistributed. |
| `file3_maione_2008_taranto.pdf` | Published Taranto paper (SCITEPRESS 14998) used for the published-parameter cross-check. | Publisher copyright. Local verification only; not redistributed. |

The processed files in `../processed/` are derived from the ship CSV and the
published parameters. They inherit the same restrictions.

Citation details, parameter tags and extraction caveats are in
`../../docs/data_sources.md` and `../../docs/data_quality_note.md`.
