# Synthetic Data Generator Logic (`scripts/generate_data.py`)

## 1. Configuration & Reproducibility
- **Random Seed**: Fixed at `RANDOM_SEED = 42` (`numpy.random.default_rng(42)` and Python `random.seed(42)`).
- **Date Range**: `2024-01-01` to `2025-12-31` (731 days, full 24 months).
- **Target Volumes**:
  - `raw_cases.csv`: **15,000** base surveillance cases + injected duplicate/fault rows.
  - `raw_daily_testing.csv`: **17,544** facility-day rows (24 sentinel facilities × 731 days) + injected duplicate/fault rows.
  - Dimension tables: 24 facilities (`DIM_REGION_FACILITY`), 6 pathogen variants (`DIM_PATHOGEN_VARIANT`), 45 demographic/risk cohorts (`DIM_PATIENT_COHORT`), 4 vaccination tiers (`DIM_VACCINATION_STATUS`).

---

## 2. Seasonality & Epidemiological Wave Model
Daily case arrival weights follow a multi-component seasonal intensity curve:
1. **Winter Respiratory Peaks**: Gaussian surge peaks centered around Day 35 (early Feb 2024), Day 375 (mid-Jan 2025), and Day 705 (early Dec 2025), driving strong winter incidence across COVID-19, Influenza-A, and RSV.
2. **Late-Summer COVID-19 Wave**: Secondary peaks around Day 215 (early Aug 2024) and Day 580 (early Aug 2025), primarily driven by Omicron subvariants.
3. **Pathogen & Variant Replacement Curves**:
   - **2024 H1**: `Omicron JN.1` dominant, co-circulating with `Influenza H1N1` and `RSV-A/B` in winter.
   - **2024 H2**: `Omicron KP.2` displaces `JN.1`; `Omicron XEC` emerges in Q4 2024 alongside `Influenza H3N2`.
   - **2025**: `Omicron XEC` and `KP.2` dominate COVID-19 circulation, with winter resurgence of `H1N1`/`H3N2` and `RSV-A/B`.
4. **Weekend Reporting Dip**: Saturday/Sunday report dates receive a 0.72× reporting weight (offset by Monday catch-up), motivating the **7-day rolling average** in downstream analytics.

---

## 3. Causal Outcome Drivers & Noise
### 3.1 Symptom Severity Score (1.0 – 10.0) & Viral Load (PCR Ct: 12.0 – 38.0)
- `viral_load_ct` is drawn from a clipped normal distribution shifted downward (higher viral load) by variant `transmissibility_index`, `Unvaccinated` status, and winter surge timing, plus Gaussian noise (`sigma = 3.2`).
- `symptom_severity_score` increases with patient `age_group`, `comorbidity_tier`, variant `severity_weight`, and lower `viral_load_ct`, and decreases with `vaccination_tier` `protection_factor`, plus Gaussian noise (`sigma = 1.1`).

### 3.2 Hospitalization (`is_hospitalized`)
Modeled via a logistic probability function:
- **Positive log-odds drivers**: Age `65+` (+1.65), Age `50-64` (+0.75), `High (3+)` comorbidities (+1.35), `Moderate (1-2)` comorbidities (+0.55), `Healthcare-Associated` transmission (+0.70), higher `symptom_severity_score` (+0.42 per point above 5), lower `viral_load_ct` (+0.07 per Ct below 24), `Rural` facility access friction (+0.20), and variant `severity_weight`.
- **Protective log-odds drivers**: `Boosted` (-1.35), `Fully Vaccinated` (-0.95), `Partial` (-0.40).
- **Noise**: Logistic stochastic draw producing a realistic **~14%–16% overall hospitalization rate**.

### 3.3 ICU Admission (`is_icu_admitted`) & Case Resolution (`case_status`)
- Only hospitalized cases are eligible for ICU admission (`P(ICU | Hospitalized)` driven by severity score, age `65+`, `High (3+)` comorbidities, and `RSV`/`H3N2` risk), yielding **~24% ICU share among hospitalized** (~3.5%–4.0% of all cases).
- **Case Status Mix**:
  - ~4.5% of cases remain unresolved (`Hospitalized_Active`, `Home_Isolation_Active`, or `Lost_to_Followup`), concentrated slightly higher near the end of 2025 (`2025-12`).
  - Among resolved cases (`Recovered` or `Deceased`), mortality probability (`Deceased`) rises sharply with ICU admission, Age `65+`, `High (3+)` comorbidities, `Unvaccinated` status, and `Rural` tier under high strain, producing a realistic **~1.8%–2.4% resolved Case Fatality Rate (CFR)**.

### 3.4 Durations & Legitimate NULLs
- `onset_date` precedes `report_date` by 1–6 days (slightly longer in `Rural` facilities).
- `length_of_stay_days` (1 to 32 days) is generated **only for hospitalized cases** (`is_hospitalized == 1`); non-hospitalized cases retain `NULL`.
- `outcome_date` and `recovery_days` are generated **only for resolved cases** (`Recovered` or `Deceased`); active and lost-to-followup cases retain `NULL`.

---

## 4. Controlled Fault Injection Manifest
Every fault injected into `data/raw/raw_cases.csv` and `data/raw/raw_daily_testing.csv` is counted deterministically and exported to `reports/injected_issues_manifest.csv` so `scripts/clean_data.py` can verify 100% remediation reconciliation.
