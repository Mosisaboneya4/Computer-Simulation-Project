# Phase 2 - Input modeling (REAL data only)

## Scope and honesty constraints
- Fitted distributions use ONLY `data/raw/alexandria_ships_2014.csv` (REAL). 
- Sample sizes: **n=12 ships** for size distributions, **n=11** for interarrival (start-to-start).
- Goodness-of-fit (KS/chi-square/Anderson-Darling) and AIC are reported, but **tests have very low power at this sample size**. Results are indicative, not definitive.
- Taranto triangular cycle times are **PUB-PARAM** and are NOT fitted here. No synthetic samples were generated and re-fitted.
- Alexandria crane/truck cycle times are **MISSING**; Phase 4 will **calibrate** (not fit) them to PUB-SIM move-rate ranges (QC 24-32, YC 15-21 moves/h).

## Data used
- Ships: 12 (2014-03-03 04:00 to 2014-03-11 11:00)
- Interarrival definition: **start-to-start** minutes from `op_start` (available). Arrival-before-berthing is MISSING.
- Ship 1 end time is inferred in source (flagged); does not affect interarrivals/sizes.

## Summary statistics (REAL)

| Dataset | n | mean | std | CV | min | median | max | skew |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| interarrival_min | 11 | 846.818 | 450.118 | 0.532 | 225.000 | 1005.000 | 1455.000 | -0.217 |
| total_teu | 12 | 794.250 | 490.436 | 0.617 | 105.000 | 690.500 | 1793.000 | 1.025 |
| discharge_teu | 12 | 494.833 | 333.680 | 0.674 | 89.000 | 484.500 | 1315.000 | 1.292 |
| load_teu | 12 | 299.417 | 238.605 | 0.797 | 16.000 | 259.500 | 923.000 | 1.686 |
| discharge_ratio | 12 | 0.636 | 0.170 | 0.267 | 0.311 | 0.684 | 0.851 | -0.624 |

## Candidate fits (indicative; low power)
Full tables: `reports/tables/*_fit.csv`. Plots: `reports/figures/*_hist_fit.png` and `*_qq_*.png`.

### interarrival_min

| Distribution | AIC | KS stat | KS p | AD stat | AD crit (5%) | Chi2 stat | Chi2 p | Chi2 bins | Params (summary) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| weibull | 167.946 | 0.2151 | 0.6154 |  |  | 3.1818 |  | 4 | c=2.094, scale=957.16 |
| gamma | 168.822 | 0.2356 | 0.5018 |  |  | 3.1818 |  | 4 | a=2.988, scale=283.37 |
| erlang | 168.822 | 0.2356 | 0.5014 |  |  | 3.1818 |  | 4 | k=3, scale=282.27 |
| lognormal | 169.971 | 0.2508 | 0.4236 |  |  | 3.1818 |  | 4 | sigma=0.644, mu=6.565 |
| exponential | 172.313 | 0.2403 | 0.4770 | 1.1935 | 1.2720 | 1.7273 | 0.1888 | 4 | scale=846.82 |
| triangular | 2901.192 | 0.3341 | 0.1349 |  |  | 3.1818 |  | 4 | min=225.00, mode=1332.00, max=1455.00 |

**Best by AIC (indicative):** weibull. Caveat: n=11 is too small for reliable selection; use as a justified assumption, not proof.

### total_teu

| Distribution | AIC | KS stat | KS p | AD stat | AD crit (5%) | Chi2 stat | Chi2 p | Chi2 bins | Params (summary) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| weibull | 183.384 | 0.2142 | 0.5692 |  |  | 0.6667 |  | 4 | shape_c=1.76; loc_fixed=0; scale=893 |
| gamma | 183.496 | 0.1882 | 0.7227 |  |  | 0.6667 |  | 4 | shape_a=2.59; loc_fixed=0; scale=307 |
| erlang | 183.649 | 0.1958 | 0.6784 |  |  | 0.0000 |  | 4 | shape_k_integer=3; loc_fixed=0; scale=265 |
| lognormal | 185.168 | 0.2208 | 0.5312 |  |  | 0.6667 |  | 4 | shape_s_sigma=0.71; loc_fixed=0; scale_exp_mu=647 |
| exponential | 186.258 | 0.2884 | 0.2233 | 1.1609 | 1.2770 | 7.3333 | 0.0068 | 4 | loc_fixed=0; scale=794 |
| triangular | 2911.841 | 0.2768 | 0.2643 |  |  | 4.6667 |  | 4 | min=105.00, mode=611.40, max=1793.00 |

**Best by AIC (indicative):** weibull. Caveat: n=12 is too small for reliable selection; use as a justified assumption, not proof.

### discharge_teu

| Distribution | AIC | KS stat | KS p | AD stat | AD crit (5%) | Chi2 stat | Chi2 p | Chi2 bins | Params (summary) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| gamma | 172.784 | 0.1500 | 0.9138 |  |  | 0.6667 |  | 4 | shape_a=2.39; loc_fixed=0; scale=207 |
| erlang | 172.991 | 0.1597 | 0.8728 |  |  | 0.6667 |  | 4 | shape_k_integer=2; loc_fixed=0; scale=247 |
| weibull | 173.034 | 0.1278 | 0.9756 |  |  | 0.6667 |  | 4 | shape_c=1.63; loc_fixed=0; scale=555 |
| lognormal | 173.323 | 0.1895 | 0.7152 |  |  | 0.6667 |  | 4 | shape_s_sigma=0.708; loc_fixed=0; scale_exp_mu=396 |
| exponential | 174.901 | 0.2272 | 0.4951 | 0.8195 | 1.2770 | 2.0000 | 0.1573 | 4 | loc_fixed=0; scale=495 |
| triangular | 2903.905 | 0.1808 | 0.7653 |  |  | 0.6667 |  | 4 | min=89.00, mode=211.60, max=1315.00 |

**Best by AIC (indicative):** gamma. Caveat: n=12 is too small for reliable selection; use as a justified assumption, not proof.

### load_teu

| Distribution | AIC | KS stat | KS p | AD stat | AD crit (5%) | Chi2 stat | Chi2 p | Chi2 bins | Params (summary) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| exponential | 162.844 | 0.2195 | 0.5386 | 0.5282 | 1.2770 | 2.0000 | 0.1573 | 4 | loc_fixed=0; scale=299 |
| weibull | 163.372 | 0.1208 | 0.9859 |  |  | 0.6667 |  | 4 | shape_c=1.34; loc_fixed=0; scale=326 |
| gamma | 163.463 | 0.1231 | 0.9830 |  |  | 0.6667 |  | 4 | shape_a=1.6; loc_fixed=0; scale=188 |
| erlang | 163.856 | 0.1125 | 0.9936 |  |  | 0.6667 |  | 4 | shape_k_integer=2; loc_fixed=0; scale=150 |
| lognormal | 165.954 | 0.1607 | 0.8684 |  |  | 0.6667 |  | 4 | shape_s_sigma=0.973; loc_fixed=0; scale_exp_mu=212 |
| triangular | 2896.128 | 0.2012 | 0.6459 |  |  | 3.3333 |  | 4 | min=16.00, mode=106.70, max=923.00 |

**Best by AIC (indicative):** exponential. Caveat: n=12 is too small for reliable selection; use as a justified assumption, not proof.

### discharge_ratio

| Distribution | AIC | KS stat | KS p | AD stat | AD crit (5%) | Chi2 stat | Chi2 p | Chi2 bins | Params (summary) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| weibull | -6.374 | 0.1587 | 0.8776 |  |  | 2.0000 |  | 4 | shape_c=4.8; loc_fixed=0; scale=0.697 |
| normal | -5.549 | 0.1831 | 0.7522 | 0.3772 | 0.6790 | 2.6667 | 0.1025 | 4 | mu=0.636; sigma=0.163 |
| gamma | -4.173 | 0.2186 | 0.5439 |  |  | 2.6667 |  | 4 | shape_a=13; loc_fixed=0; scale=0.0491 |
| lognormal | -3.156 | 0.2337 | 0.4600 |  |  | 2.6667 |  | 4 | shape_s_sigma=0.293; loc_fixed=0; scale_exp_mu=0.612 |
| triangular | 2758.380 | 0.2302 | 0.4786 |  |  | 4.6667 |  | 4 | min=0.31, mode=0.69, max=0.85 |

**Best by AIC (indicative):** weibull. Caveat: n=12 is too small for reliable selection; use as a justified assumption, not proof.

## Interarrival decision (required by Phase 2) ? CONFIRMED

- Observed interarrival CV = 0.531 (< 1), which is **more regular than Poisson/exponential** (Poisson would imply CV ~ 1).
- With n=11, no test can reject exponential with confidence; however, the CV and AIC comparison are used as a practical selection rule.
- **Selected for 4-week stochastic generation (CONFIRMED):** Erlang(k=3, scale=282.27 min) (gamma fit a=2.99 rounded to k=3; mean=k*scale=846.8 min; Erlang CV=1/sqrt(3)=0.577, close to observed 0.531). AIC is nearly tied with gamma/Weibull (Weibull best by AIC 167.95 vs Erlang 168.82, delta~0.9). **The report must state: n=11 cannot reliably discriminate between Erlang/gamma/Weibull/exponential; the choice is an assumption justified by CV and interpretability, not proof.**
- **Sensitivity alternative:** exponential(mean=846.8 min) retained as a baseline stress-test because it produces higher variability; gamma/Weibull/lognormal also reported.
- **Validation runs:** replay real ship timestamps/TEUs (no synthetic arrivals) for the 12-ship baseline.

## Time-varying arrival check

- Checked start hour/day and interarrival sequence (`reports/figures/arrival_pattern_check.png`, `reports/tables/arrival_time_check.csv`).
- With only 12 ships over ~8.3 days, there is **insufficient evidence** to specify a time-varying (non-stationary) arrival-rate function. Forcing an hourly pattern would overfit.
- **Decision:** use a stationary interarrival model for 4-week generation; document as assumption/limitation.

## Ship-size handling (CONFIRMED with additions)

- Fitted candidates for total TEU, discharge TEU, load TEU, and discharge ratio (n=12). Real totals: 9,531 TEU in 5,875 containers (2,219 20ft + 3,656 40ft), 1.622 TEU/container, 37.8% 20ft containers (DERIVED from CSV).
- **Confirmed generation rule (4-week stochastic runs):**
  - (a) Sample discharge_share (discharge TEU / total TEU) from a fitted/bootstrapped distribution of the 12 real ships (not a fixed ratio). Empirical mean 0.636, min 0.311, max 0.851.
  - (b) Generate 20ft/40ft container mix. Real observed: 5,875 containers for 9,531 TEU (~1.62 TEU/container, 37.8% 20ft). **Count crane moves in CONTAINERS; report throughput in TEU.** Conversion/mix must be documented and consistent.
  - (c) Clamp generated TEU per ship near observed range 105?1,793; document any extension.
- Joint dependence (ship size vs service time/resources) is unobserved; small-n caveat applies.

## Random streams / CRN

- Implemented `RandomStreams(master_seed)` in `src/terminal/inputs.py` with named independent streams (deterministic child seeds per stream name).
- CRN support: same `master_seed` + same stream names across scenarios => identical random draws for the same process. Demo: `reports/tables/crn_stream_demo.csv`.
- Proposed stream names: `ship_interarrival`, `ship_total_teu`, `ship_discharge_ratio`, `qc_handle`, `truck_travel_loaded`, `truck_travel_empty`, `yc_handle`, etc. (final list in Phase 4).

## Taranto/PUB-PARAM note (no fitting)

- Taranto QC/YC cycle times remain PUB-PARAM triangulars from Maione (2008) Tables 6-7; they will be used only in Taranto verification.
- Alexandria crane/truck service mechanics remain to be CALIBRATED in Phase 4 to PUB-SIM move-rate ranges (QC 24-32, YC 15-21 moves/h); calibration will be documented separately from fitting.
