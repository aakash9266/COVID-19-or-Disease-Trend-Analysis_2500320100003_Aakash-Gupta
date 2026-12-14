# Problem Definition: COVID-19 & Respiratory Disease Trend Analysis

## 1. Problem Statement
Public health networks monitoring co-circulating respiratory diseases such as COVID-19, Influenza-A, and RSV struggle to distinguish true epidemiological surges from reporting artifacts, fragmented facility logs, and inconsistent clinical data entry across regions. Without an integrated relational model linking individual case outcomes to daily testing volumes, variant shifts, and vaccination cohorts, decision-makers cannot accurately measure hospitalization pressure, Case Fatality Rates, or regional disparities in real time. This project designs and implements an end-to-end, reproducible disease surveillance analytics pipeline—spanning data cleaning, Oracle star-schema modeling, Python statistical analysis, Power BI, and an interactive Streamlit dashboard—to transform raw multi-facility surveillance feeds into reliable, decision-ready epidemiological insights.

---

## 2. Project Objectives
1. **Build a Reproducible Surveillance Data Pipeline**: Generate and clean a 24-month multi-table synthetic disease surveillance dataset (~15,000 case records and ~12,000 daily testing logs) while detecting, logging, and remediating at least 10 categories of injected data-quality anomalies with 100% traceability against `reports/injected_issues_manifest.csv`.
2. **Design an Enterprise Oracle SQL Star Schema**: Model 5 dimension tables (`DIM_DATE`, `DIM_REGION_FACILITY`, `DIM_PATHOGEN_VARIANT`, `DIM_PATIENT_COHORT`, `DIM_VACCINATION_STATUS`) and 2 fact tables (`FACT_DISEASE_CASES`, `FACT_DAILY_TESTING`) with enforced constraints, role-playing date keys, analytical views, and 12 multi-pattern Oracle SQL queries.
3. **Quantify Core Epidemiological KPIs & Clinical Drivers**: Compute 10+ standardized public health metrics—including 7-day rolling case trends, Hospitalization Rate, resolved Case Fatality Rate (CFR), Test Positivity Rate, ICU utilization, Length of Stay (LOS), and incidence per 100k population—across demographic, variant, and geographic segments.
4. **Deliver Multi-Platform Interactive Decision Tools**: Publish a reproducible Jupyter Notebook, Power BI dashboard blueprint (with verified DAX measures and setup guide), and a responsive Streamlit web application where all KPIs, charts, and insights dynamically respond to user filters.

---

## 3. Business & Epidemiological Questions
1. **Volume & Geographic Distribution**: How many confirmed disease cases and hospitalizations occurred across the 6 regions and 24 sentinel facilities, and which regions carry the highest population-adjusted incidence per 100,000 residents?
2. **Rate & Severity Comparison**: How do Hospitalization Rate (%), ICU Admission Rate (%), and resolved Case Fatality Rate (CFR %) differ across vaccination tiers (`Unvaccinated` vs. `Boosted`) and comorbidity levels?
3. **Trend Over Time & Seasonality**: How did weekly/monthly confirmed cases, 7-day rolling averages, and Test Positivity Rates evolve over the 24-month period (`2024–2025`), and when did winter surge peaks occur?
4. **Driver & Relationship Analysis**: How strongly do patient age group, viral load (PCR Ct value), pathogen variant, and rural vs. metro facility tier influence hospitalization probability and hospital Length of Stay (LOS)?
5. **Top & Bottom Performers / Outliers**: Which sentinel facilities and pathogen variants rank in the top and bottom 5 for Test Positivity Rate, average LOS, and resolved CFR, and where are active/unresolved reporting backlogs concentrated?

---

## 4. Project Scope and Limitations
### Scope
- **Temporal Scope**: 24 full months (`2024-01-01` to `2025-12-31`), covering multiple seasonal waves and variant transitions.
- **Pathogen Scope**: COVID-19 (`Omicron JN.1`, `Omicron KP.2`, `Omicron XEC`), Influenza-A (`H1N1`, `H3N2`), and `RSV-A/B`.
- **Technical Scope**: Python data engineering & EDA, Oracle SQL DDL/DML/queries/views, Jupyter Notebook storytelling, Power BI DAX & 3-page layout specification, and Streamlit interactive web app.

### Limitations
- **Synthetic Data Basis**: Data is generated via probabilistic rules rather than live hospital EHR feeds; insights reflect programmed epidemiological relationships rather than real-world clinical trials.
- **Cohort-Level Demographics**: Demographics are grouped into standardized cohorts (`age_group`, `comorbidity_tier`) rather than continuous patient-level medical histories to uphold privacy-by-design.
- **No Real-Time HL7/FHIR Streaming**: Ingestion operates on batch CSV extracts (`data/raw/`) rather than live clinical message queues.
- **Environment Constraints**: Oracle Database server and Power BI Desktop are not installed in the local execution sandbox; Oracle SQL scripts are syntax-audited for Oracle compliance, and Power BI is delivered with clean CSV feeds, `.dax` definitions, and step-by-step build instructions.

---

## 5. Measurable Key Performance Indicators (KPIs)
All denominators are explicitly guarded against zero-division (`NULLIF` in SQL, conditional checks in Python/DAX). Counts and rates are always reported separately.

1. **Total Confirmed Cases**
   - *Formula*: `COUNT(case_id)`
   - *Description*: Total validated surveillance cases in the selected window after deduplication and integrity checks.
2. **7-Day Rolling Daily Cases**
   - *Formula*: `SUM(daily_cases over [t-6, t]) / 7`
   - *Description*: Smooths weekday vs. weekend reporting dips to reveal true epidemic trajectory.
3. **Hospitalization Rate (%)**
   - *Formula*: `(COUNT(is_hospitalized = 1) / NULLIF(COUNT(case_id), 0)) * 100`
   - *Numerator / Denominator / Period*: Inpatient admissions / Total confirmed cases / Monthly or filter window.
4. **Case Fatality Rate (CFR %)**
   - *Formula*: `(COUNT(case_status = 'Deceased') / NULLIF(COUNT(case_status IN ('Recovered', 'Deceased')), 0)) * 100`
   - *Numerator / Denominator / Period*: Confirmed deaths / Resolved cases only (excludes active and lost-to-followup cases to avoid downward bias) / Monthly or filter window.
5. **Recovery Rate (%)**
   - *Formula*: `(COUNT(case_status = 'Recovered') / NULLIF(COUNT(case_status IN ('Recovered', 'Deceased')), 0)) * 100`
   - *Numerator / Denominator / Period*: Recovered cases / Resolved cases / Selected window.
6. **ICU Admission Rate Among Hospitalized (%)**
   - *Formula*: `(COUNT(is_icu_admitted = 1) / NULLIF(COUNT(is_hospitalized = 1), 0)) * 100`
   - *Numerator / Denominator / Period*: ICU admissions / Hospitalized cases / Selected window.
7. **Test Positivity Rate (%)**
   - *Formula*: `(SUM(positive_tests) / NULLIF(SUM(tests_conducted), 0)) * 100`
   - *Numerator / Denominator / Period*: Positive diagnostic tests / Total diagnostic tests from `FACT_DAILY_TESTING` / Daily or Monthly.
8. **Average & Median Length of Stay (LOS, Days)**
   - *Formula*: `AVG(length_of_stay_days)` and `MEDIAN(length_of_stay_days)` where `length_of_stay_days IS NOT NULL`
   - *Description*: Computed strictly over hospitalized cases with recorded discharge/outcome stay; missing values are never coerced to zero.
9. **Incidence Rate per 100,000 Population**
   - *Formula*: `(COUNT(case_id) / NULLIF(SUM(distinct catchment_population), 0)) * 100000`
   - *Description*: Normalizes disease burden across regions of different population sizes.
10. **Month-over-Month (MoM) Case Growth (%)**
    - *Formula*: `((Cases_t - Cases_{t-1}) / NULLIF(Cases_{t-1}, 0)) * 100`
    - *Description*: Measures acceleration or deceleration of monthly epidemic spread.
11. **Top Pathogen/Variant Share (%)**
    - *Formula*: `(Cases_top_variant / NULLIF(Total_Cases, 0)) * 100`
    - *Description*: Tracks pathogen dominance and variant replacement across waves.
