# COVID-19 & Respiratory Disease Trend Analysis (`COVID-19-Disease-Trend-Analysis`)

An end-to-end, industry-oriented healthcare data analytics project simulating multi-region epidemiological surveillance for **Aegis National Public Health Surveillance Network (ANPHSN)** across **24 months (2024–2025)**. The project spans problem definition, SRS, reproducible synthetic data generation with controlled fault injection, Python data cleaning with audit logs, Oracle SQL star-schema modeling, KPI analytics & visualizations, Jupyter Notebook storytelling, Power BI DAX blueprint, and an interactive Streamlit web dashboard.

> **Ethics & Synthetic Data Notice**: All datasets in this repository are **100% synthetic** (`RANDOM_SEED = 42`), containing zero personally identifiable information (PII). Protected attributes (`age_group`, `biological_sex`) are used solely for fairness/equity monitoring. Outputs describe programmed relationships in synthetic data only and **must not be used for medical advice or decisions about individuals**.

---

## 1. Problem Statement
Public health networks monitoring co-circulating respiratory diseases such as COVID-19, Influenza-A, and RSV struggle to distinguish true epidemiological surges from reporting artifacts, fragmented facility logs, and inconsistent clinical data entry across regions. Without an integrated relational model linking individual case outcomes to daily testing volumes, variant shifts, and vaccination cohorts, decision-makers cannot accurately measure hospitalization pressure, Case Fatality Rates, or regional disparities in real time. This project designs and implements an end-to-end, reproducible disease surveillance analytics pipeline—spanning data cleaning, Oracle star-schema modeling, Python statistical analysis, Power BI, and an interactive Streamlit dashboard—to transform raw multi-facility surveillance feeds into reliable, decision-ready epidemiological insights.

---

## 2. Project Objectives
1. **Reproducible Surveillance Pipeline**: Generate and clean 24 months of multi-table disease surveillance data (`15,180` raw cases -> `14,940` cleaned; `17,614` raw daily testing logs -> `17,519` cleaned) with full anomaly reconciliation against [`reports/injected_issues_manifest.csv`](file:///C:/Users/Aakash/OneDrive/Documents/HCL_PROJECT/COVID-19-Disease-Trend-Analysis/reports/injected_issues_manifest.csv).
2. **Oracle SQL Star Schema**: Model 5 conformed dimensions (`DIM_DATE`, `DIM_REGION_FACILITY`, `DIM_PATHOGEN_VARIANT`, `DIM_PATIENT_COHORT`, `DIM_VACCINATION_STATUS`) and 2 fact tables (`FACT_DISEASE_CASES`, `FACT_DAILY_TESTING`) with constraints, views, and 12 multi-pattern analytical queries.
3. **Standardized Epidemiological KPIs**: Compute 10+ guarded KPIs—including 7-day rolling cases, Hospitalization Rate, resolved CFR, ICU Rate, Test Positivity Rate, Length of Stay (LOS), and Incidence per 100k population.
4. **Interactive Decision Delivery**: Provide a self-contained Jupyter Notebook, Power BI 3-page dashboard blueprint + DAX library, and a responsive Streamlit web application.

---

## 3. Technologies Used
- **Python 3.10+** (`pandas`, `numpy`, `matplotlib`, `seaborn`, `plotly`, `scikit-learn`)
- **Oracle SQL (19c/21c+)** (DDL constraints, role-playing `DIM_DATE`, analytic window functions, CTEs)
- **Jupyter Notebook** (`nbformat`, `nbconvert`)
- **Power BI** (3-page Star Schema layout & DAX measures)
- **Streamlit** (interactive multi-section web application with dynamic filtering)

---

## 4. Dataset Description & Public Dataset Evaluation
- **Public Datasets Evaluated** (details in [`docs/topic_design.md`](file:///C:/Users/Aakash/OneDrive/Documents/HCL_PROJECT/COVID-19-Disease-Trend-Analysis/docs/topic_design.md)):
  1. *Our World in Data (OWID) COVID-19 Dataset* (`CC BY 4.0`, macro country level; lacks patient-cohort/variant relational tables).
  2. *JHU CSSE COVID-19 Repository* (`CC BY 4.0`, aggregate time-series; discontinued Mar 2023).
  3. *CDC COVID-19 Case Surveillance Public Use Data* (U.S. Public Domain; discontinued Jul 2024; multi-million-row archive without daily facility testing denominators).
- **Selected Approach**: Reproducible synthetic relational data (`scripts/generate_data.py`) providing 7 interconnected star-schema tables, dual-grain case + daily testing logs, and 21 logged data-quality anomalies/checks.

---

## 5. Repository Architecture
```text
COVID-19-Disease-Trend-Analysis/
├── .streamlit/
│   └── config.toml                          # Streamlit UI theme
├── app/
│   └── streamlit_app.py                     # Interactive Streamlit dashboard
├── data/
│   ├── raw/                                 # Generated raw CSVs with injected faults
│   └── clean/                               # Validated star-schema CSVs & quarantine logs
├── docs/
│   ├── topic_design.md                      # Domain, grain, drivers, KPIs, ethics
│   ├── problem_statement.md                 # 3-sentence problem, objectives, questions
│   ├── SRS.md                               # Functional, non-functional & acceptance specs
│   ├── generator_logic.md                   # Seasonality, causal drivers & noise rules
│   ├── data_dictionary.md & .csv            # Complete field-level schema & rules
│   ├── er_diagram.mmd                       # Mermaid ER diagram
│   ├── star_schema.md                       # Star schema & draw.io instructions
│   └── insights.md                          # Verified findings & recommendations
├── notebooks/
│   └── COVID_19_Disease_Trend_Analysis.ipynb
├── powerbi/
│   ├── measures.dax                         # Verified Power BI DAX measures
│   └── powerbi_setup_guide.md               # 3-page layout & import instructions
├── reports/
│   ├── charts/                              # 7 publication-grade PNG charts
│   ├── kpis.json                            # Computed headline & segment KPIs
│   ├── injected_issues_manifest.csv         # Ground-truth fault injection counts
│   ├── data_quality_log.csv                 # Cleaning audit log
│   └── data_quality_summary.json            # Row reconciliation summary
├── scripts/
│   ├── generate_data.py                     # Reproducible synthetic generator
│   ├── clean_data.py                        # Pandas cleaning & quarantine pipeline
│   └── analyze_data.py                      # KPI calculation, charts & baseline model
├── sql/
│   ├── oracle_schema.sql                    # Oracle DDL + PK/FK/CHECK/Indexes
│   ├── oracle_load.sql                      # SQLcl & SQL*Loader import instructions
│   ├── oracle_views.sql                     # 4 reusable Oracle analytical views
│   └── oracle_queries.sql                   # 12 analytical queries (CTEs, RANK, LAG)
├── .gitignore
├── requirements.txt
└── README.md
```

---

## 6. Installation & Execution

### 6.1 Local Environment Setup
```bash
cd COVID-19-Disease-Trend-Analysis
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 6.2 Run the End-to-End Python Pipeline
Execute from the project root (`COVID-19-Disease-Trend-Analysis/`):
```bash
python scripts/generate_data.py
python scripts/clean_data.py
python scripts/analyze_data.py
```
Outputs are written deterministically to `data/raw/`, `data/clean/`, `reports/kpis.json`, `reports/data_quality_log.csv`, and `reports/charts/`.

### 6.3 Run the Jupyter Notebook
```bash
python -m jupyter lab notebooks/COVID_19_Disease_Trend_Analysis.ipynb
```
*(Or execute headlessly: `python -m jupyter nbconvert --to notebook --execute --inplace notebooks/COVID_19_Disease_Trend_Analysis.ipynb`)*

### 6.4 Execute Oracle SQL Scripts
1. Connect to an Oracle Database (19c/21c+) PDB using **SQLcl** or **Oracle SQL Developer**.
2. Run [`sql/oracle_schema.sql`](file:///C:/Users/Aakash/OneDrive/Documents/HCL_PROJECT/COVID-19-Disease-Trend-Analysis/sql/oracle_schema.sql) to create all 7 tables, constraints, and indexes.
3. Follow [`sql/oracle_load.sql`](file:///C:/Users/Aakash/OneDrive/Documents/HCL_PROJECT/COVID-19-Disease-Trend-Analysis/sql/oracle_load.sql) (`LOAD` via SQLcl or `sqlldr`) to load `data/clean/*.csv`.
4. Run [`sql/oracle_views.sql`](file:///C:/Users/Aakash/OneDrive/Documents/HCL_PROJECT/COVID-19-Disease-Trend-Analysis/sql/oracle_views.sql) and [`sql/oracle_queries.sql`](file:///C:/Users/Aakash/OneDrive/Documents/HCL_PROJECT/COVID-19-Disease-Trend-Analysis/sql/oracle_queries.sql).

---

## 7. Streamlit Web App (Run Locally & Deploy)
### Run Locally
```bash
streamlit run app/streamlit_app.py
```
The app reads `data/clean/*.csv` via relative paths (`Path(__file__).resolve().parent.parent / "data" / "clean"`).

### Deploy to Streamlit Community Cloud
1. Ensure `data/clean/*.csv` (dimension & fact CSVs—approx. ~3 MB total), `.streamlit/config.toml`, `app/streamlit_app.py`, and `requirements.txt` are committed to your GitHub repository (do **not** ignore `data/clean/` in `.gitignore` if deploying directly from GitHub).
2. Sign in to [share.streamlit.io](https://share.streamlit.io/) and click **New app**.
3. Select your repository, branch, and set **Main file path** to `app/streamlit_app.py`.
4. Click **Deploy**. *(Note: This app has not yet been deployed to Streamlit Community Cloud from this local workspace.)*

---

## 8. Power BI Dashboard Setup
Power BI Desktop was not available in the build environment, so no `.pbix` binary is committed. Complete build instructions, star-schema relationship rules, 3-page layout specifications, and verified DAX formulas are provided in:
- [`powerbi/powerbi_setup_guide.md`](file:///C:/Users/Aakash/OneDrive/Documents/HCL_PROJECT/COVID-19-Disease-Trend-Analysis/powerbi/powerbi_setup_guide.md)
- [`powerbi/measures.dax`](file:///C:/Users/Aakash/OneDrive/Documents/HCL_PROJECT/COVID-19-Disease-Trend-Analysis/powerbi/measures.dax)

---

## 9. Analytical Charts Gallery
All 7 charts are automatically generated from cleaned data into `reports/charts/`:
- `01_daily_weekly_trend_rolling_avg.png` — 24-month daily cases, 7-day rolling average, and 7-day positivity curve.
- `02_pathogen_variant_distribution.png` — Variant distribution & monthly replacement (`JN.1` -> `KP.2` -> `XEC`).
- `03_hospitalization_cfr_by_vaccination_age.png` — Hospitalization Rate & Resolved CFR across Vaccination Tiers and Age Groups.
- `04_los_severity_by_outcome.png` — Hospital LOS (General Ward vs. ICU) and PCR Viral Load (Ct) distributions.
- `05_top_bottom_facilities_positivity_los.png` — Top 5 / Bottom 5 facilities by positivity & regional incidence per 100k.
- `06_age_vax_heatmap_and_correlations.png` — Age × Vaccination Hospitalization Rate heatmap & clinical correlation matrix.
- `07_optional_baseline_model_associations.png` — Optional balanced Logistic Regression baseline feature associations.

---

## 10. Key Findings Summary
- **Headline Volume & Rates**: `14,940` cleaned cases (`2,057` hospitalized = **`13.77%`**; `456` ICU = **`22.17%`** of hospitalized), **`1.56%`** resolved CFR (`224 / 14,391` resolved cases; `549` unresolved excluded), **`7.69%`** test positivity (`160,612 / 2,089,192` tests), and **`8.06 days`** mean LOS (median **`8.0 days`**).
- **Winter Surge Peak**: Volume peaked in **January 2025** (`1,328` cases; peak 7-day average **`48.29`/day** on `2025-01-11`) following a **`+104.33%` MoM** jump in December 2024.
- **Vaccination & Age Drivers**: `Unvaccinated` cases experienced **`23.25%`** hospitalization and **`3.03%`** CFR vs. **`10.65%`** and **`1.00%`** for `Boosted`; `65+` cases had **`30.56%`** hospitalization and **`4.83%`** CFR vs. **`4.69%`** and **`0.28%`** in `18-34`.
- **Regional Incidence**: `Coastal` (**`362.62`/100k**) and `North` (**`346.67`/100k**) led population-adjusted burden.

---

## 11. Limitations & Future Improvements
- **Limitations**: Synthetic probabilistic dataset; cohort-level demographic grouping; batch CSV ingestion without live Oracle/Power BI runtime in the local sandbox.
- **Future Improvements**: Connect `clean_data.py` to live HL7/FHIR or CDC open APIs, containerize Oracle XE + Streamlit via Docker Compose, and add automated pytest unit tests for ETL invariants.
