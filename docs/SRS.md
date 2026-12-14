# Software Requirements Specification (SRS)
**Project**: COVID-19 & Respiratory Disease Trend Analysis (`COVID-19-Disease-Trend-Analysis`)  
**Organization**: Aegis National Public Health Surveillance Network (ANPHSN)  
**Version**: 1.0  

---

## 1. Introduction
### 1.1 Purpose
This Software Requirements Specification defines the functional, non-functional, data, and acceptance requirements for the **COVID-19 & Respiratory Disease Trend Analysis** analytics platform. It serves as the technical blueprint governing synthetic data generation, Python data cleaning, Oracle relational/star-schema modeling, exploratory analysis, Power BI reporting, and Streamlit dashboard deployment.

### 1.2 Scope
The system ingests multi-facility surveillance feeds covering 24 months (`2024-01-01` to `2025-12-31`), remediates injected data-quality anomalies with full audit logging, computes standardized epidemiological KPIs, and delivers interactive visual analytics across Jupyter, Power BI, and Streamlit.

### 1.3 Objectives
- Guarantee 100% reproducible data generation and deterministic cleaning.
- Enforce strict epidemiological denominator hygiene (separating counts, rates, active cases, and missing values).
- Provide Oracle SQL compatibility alongside interactive Python/Streamlit analytics.

### 1.4 Intended Audience
- **Data Analysts / Data Engineers** maintaining the ETL, SQL warehouse, and Python pipeline.
- **Public Health Decision-Makers** (Regional Epidemiologists, Hospital Capacity Planners) consuming dashboards.
- **Academic Evaluators** assessing technical rigor, documentation, and reproducibility.

---

## 2. Overall Description
### 2.1 User Roles
| Role | Responsibilities & Permissions |
| :--- | :--- |
| **Data Analyst** | Executes `generate_data.py`, `clean_data.py`, `analyze_data.py`, validates `data_quality_log.csv`, writes Oracle SQL queries, and maintains Jupyter notebooks. |
| **Public Health Decision-Maker** | Filters Streamlit and Power BI dashboards by date, region, pathogen, age cohort, and vaccination tier to monitor surges, CFR, and ICU capacity. |
| **Academic / Technical Evaluator** | Reviews SRS, data dictionary, ER/star schema, SQL correctness, KPI definitions, reproducibility, and ethical compliance. |

### 2.2 System Environment
- **OS & Runtime**: Windows / Linux, Python 3.10+ (validated on Python 3.14.0).
- **Libraries**: `pandas`, `numpy`, `matplotlib`, `seaborn`, `plotly`, `scikit-learn`, `streamlit`, `jupyter`, `nbconvert`.
- **Database Target**: Oracle Database 19c/21c+ compatible SQL (`NUMBER`, `VARCHAR2`, `DATE`, `CHECK` constraints, analytic window functions).
- **BI & Web Tools**: Microsoft Power BI Desktop (DAX & CSV model blueprint) and Streamlit Web Framework.

### 2.3 Assumptions, Dependencies, and Constraints
- **Assumptions**: Daily testing logs and individual case reports originate from the same 24 sentinel facilities using shared `facility_id` and `variant_id` keys.
- **Dependencies**: Relative path execution from the project root (`COVID-19-Disease-Trend-Analysis/`); Python packages listed in `requirements.txt`.
- **Constraints**: No live network database or Power BI Desktop binary is present in the execution sandbox; Oracle SQL and Power BI deliverables must be self-contained, syntax-verified, and accompanied by clear manual import instructions.

---

## 3. Functional Requirements
| ID | Category | Description | Priority |
| :--- | :--- | :--- | :--- |
| **FR1** | Data Generation | Generate 7 interconnected raw CSV tables in `data/raw/` spanning >= 24 months with fixed seed, seasonality, outcome drivers, and >= 10,000 main fact rows. | High |
| **FR2** | Fault Injection | Inject >= 8 categories of controlled data-quality issues (duplicates, missing values, casing/typos, bad dates, negative durations, impossible numerics, orphan FKs, inconsistent flags, legitimate NULLs) and log counts to `reports/injected_issues_manifest.csv`. | High |
| **FR3** | Data Cleaning | Read `data/raw/`, standardize text/flags, parse multi-format dates, remediate or quarantine invalid records without silent deletion, preserve legitimate NULLs, validate FKs, and write to `data/clean/` plus `reports/data_quality_log.csv`. | High |
| **FR4** | Database Schema | Define Oracle SQL DDL (`sql/oracle_schema.sql`) implementing `FACT_DISEASE_CASES`, `FACT_DAILY_TESTING`, and 5 `DIM_*` tables with PKs, FKs, CHECK constraints, and indexes. | High |
| **FR5** | SQL Analytics | Provide `sql/oracle_load.sql`, `sql/oracle_views.sql`, and `sql/oracle_queries.sql` with >= 10 analytical queries using `JOIN`, `LEFT JOIN`, `CASE WHEN`, CTEs, subqueries, `RANK()`, `ROW_NUMBER()`, and `LAG()`. | High |
| **FR6** | KPI Calculation | Compute >= 10 epidemiological KPIs with zero-division protection and separate count/rate handling, saving output to `reports/kpis.json`. | High |
| **FR7** | Visualizations | Generate >= 6 publication-grade Matplotlib/Seaborn charts in `reports/charts/` covering trends, distributions, rates, rankings, and correlations. | High |
| **FR8** | Notebook | Deliver `notebooks/COVID_19_Disease_Trend_Analysis.ipynb` covering all 16 sections with explanatory Markdown before each code cell and clean top-to-bottom execution. | High |
| **FR9** | Power BI Assets | Provide a 3-page dashboard blueprint, verified DAX measures (`powerbi/measures.dax`), star-schema model instructions, and clean CSV exports. | Medium |
| **FR10** | Streamlit App | Build `app/streamlit_app.py` with multi-section navigation, >= 4 KPI cards, >= 4 Plotly charts, dynamic sidebar filters, dynamic insight text, CSV download, empty-filter handling, and source/synthetic caption. | High |
| **FR11** | Baseline Modeling | (Optional stretch) Train a clearly-labeled scikit-learn hospitalization-association baseline model handling class imbalance and reporting Precision/Recall/PR-AUC and feature importance. | Low |

---

## 4. Non-Functional Requirements
| ID | Quality Attribute | Requirement | Measurement Method | Expected Standard |
| :--- | :--- | :--- | :--- | :--- |
| **NFR1** | Performance | Data generation, cleaning, and analysis scripts execute quickly without excessive memory use. | Wall-clock timing of Python scripts | Each script completes in < 30 seconds |
| **NFR2** | Reproducibility | Identical raw data, clean outputs, KPIs, and charts across repeated runs. | Fixed seed (`RANDOM_SEED = 42`) + diff check | 100% deterministic output |
| **NFR3** | Data Accuracy | Every injected issue is accounted for in cleaning logs; zero invalid negative durations or orphan FKs remain in `data/clean/`. | Cross-check `injected_issues_manifest.csv` vs `data_quality_log.csv` + assertions | 100% reconciliation & 0 schema violations |
| **NFR4** | Maintainability | Modular functions, clear comments, relative paths, and PEP 8 readability. | Code review & relative path test | Zero hardcoded absolute user paths in scripts |
| **NFR5** | Usability | Clear chart titles/labels, accessible theme (`.streamlit/config.toml`), and graceful empty-filter handling. | Interactive Streamlit verification | Zero crashes on empty filters or edge selections |
| **NFR6** | Reliability | Zero-division guards across all Python, SQL, and DAX rate formulas. | Edge-case unit checks & SQL `NULLIF` review | Zero `ZeroDivisionError` or `NaN` propagation |
| **NFR7** | Privacy & Ethics | Strictly synthetic records; protected attributes used solely for disparity monitoring; non-clinical disclaimer displayed. | Schema audit & UI/docs inspection | Zero PII fields; explicit disclaimer in docs & app |

---

## 5. Data Requirements
- **Raw Tables (`data/raw/`)**: `raw_dim_region_facility.csv`, `raw_dim_pathogen_variant.csv`, `raw_dim_patient_cohort.csv`, `raw_dim_vaccination_status.csv`, `raw_cases.csv`, `raw_daily_testing.csv`.
- **Clean Tables (`data/clean/`)**: `dim_date.csv`, `dim_region_facility.csv`, `dim_pathogen_variant.csv`, `dim_patient_cohort.csv`, `dim_vaccination_status.csv`, `fact_disease_cases.csv`, `fact_daily_testing.csv`, plus `quarantined_cases.csv` (rejected orphan/unrecoverable rows logged transparently rather than silently dropped).
- **Schema Consistency**: Column names and data types remain identical across `data/clean/*.csv`, `sql/oracle_schema.sql`, `powerbi/`, and `app/streamlit_app.py`.

---

## 6. Acceptance Criteria
1. All 14 prompt sections and deliverables exist under `COVID-19-Disease-Trend-Analysis/`.
2. `scripts/generate_data.py`, `scripts/clean_data.py`, and `scripts/analyze_data.py` run cleanly from start to finish with exit code 0.
3. `reports/data_quality_log.csv` reconciles every anomaly recorded in `reports/injected_issues_manifest.csv`.
4. `reports/kpis.json` and at least 6 charts in `reports/charts/` are generated strictly from `data/clean/`.
5. `notebooks/COVID_19_Disease_Trend_Analysis.ipynb` executes cleanly end-to-end without errors.
6. `app/streamlit_app.py` launches cleanly, renders all sections/KPIs/charts, updates dynamically on filters, and survives empty filter selections.
7. Every quantitative claim in `docs/insights.md` and `README.md` matches actual computed outputs.
