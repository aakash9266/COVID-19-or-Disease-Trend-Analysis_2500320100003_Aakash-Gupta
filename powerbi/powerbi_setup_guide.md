# Power BI Dashboard Build & Layout Guide

> **Environment Note**: Power BI Desktop is not installed in this execution environment, so no `.pbix` file has been pre-generated. Follow the verified, step-by-step instructions below using the cleaned CSV tables in `data/clean/` and the DAX definitions in [`powerbi/measures.dax`](file:///C:/Users/Aakash/OneDrive/Documents/HCL_PROJECT/COVID-19-Disease-Trend-Analysis/powerbi/measures.dax) to build and save `COVID_19_Disease_Trend_Dashboard.pbix`.

---

## 1. Data Import & Star Schema Model Setup
1. Open **Power BI Desktop** -> **Get Data -> Text/CSV** and import all 7 clean tables from `data/clean/`:
   - `dim_date.csv` -> rename query to `DIM_DATE`
   - `dim_region_facility.csv` -> `DIM_REGION_FACILITY`
   - `dim_pathogen_variant.csv` -> `DIM_PATHOGEN_VARIANT`
   - `dim_patient_cohort.csv` -> `DIM_PATIENT_COHORT`
   - `dim_vaccination_status.csv` -> `DIM_VACCINATION_STATUS`
   - `fact_disease_cases.csv` -> `FACT_DISEASE_CASES`
   - `fact_daily_testing.csv` -> `FACT_DAILY_TESTING`
2. In **Power Query Editor**, verify data types:
   - `DIM_DATE[full_date]`, `FACT_DISEASE_CASES[report_date]`, `onset_date`, `outcome_date`, and `FACT_DAILY_TESTING[log_date]` as **Date**.
   - `*_date_key` columns as **Whole Number**.
   - `length_of_stay_days`, `recovery_days`, `symptom_severity_score`, `viral_load_ct`, `treatment_cost_usd` as **Decimal Number** (keep blanks as `null`, never replace with `0`).
3. **Mark Date Table**: Right-click `DIM_DATE` -> **Mark as date table** -> select `full_date`.
4. **Configure Relationships (Model View)**:
   - `DIM_DATE[date_key]` (`1`) -> `FACT_DISEASE_CASES[report_date_key]` (`*`, **Active**)
   - `DIM_DATE[date_key]` (`1`) -> `FACT_DISEASE_CASES[outcome_date_key]` (`*`, **Inactive** — used by `USERELATIONSHIP` measure)
   - `DIM_DATE[date_key]` (`1`) -> `FACT_DAILY_TESTING[log_date_key]` (`*`, **Active**)
   - `DIM_REGION_FACILITY[facility_id]` (`1`) -> `FACT_DISEASE_CASES[facility_id]` (`*`) and `FACT_DAILY_TESTING[facility_id]` (`*`)
   - `DIM_PATHOGEN_VARIANT[variant_id]` (`1`) -> `FACT_DISEASE_CASES[variant_id]` (`*`) and `FACT_DAILY_TESTING[variant_id]` (`*`)
   - `DIM_PATIENT_COHORT[cohort_id]` (`1`) -> `FACT_DISEASE_CASES[cohort_id]` (`*`)
   - `DIM_VACCINATION_STATUS[vax_status_id]` (`1`) -> `FACT_DISEASE_CASES[vax_status_id]` (`*`)
5. **Create Hierarchies**:
   - In `DIM_DATE`: `Calendar Hierarchy` (`year` > `quarter` > `month_name`).
   - In `DIM_PATHOGEN_VARIANT`: `Pathogen Hierarchy` (`disease_name` > `variant_name`).
   - In `DIM_REGION_FACILITY`: `Geography Hierarchy` (`region_name` > `urban_rural_tier` > `facility_name`).
6. **Add DAX Measures**: Create a dedicated `_Measures` display table and paste every measure from [`powerbi/measures.dax`](file:///C:/Users/Aakash/OneDrive/Documents/HCL_PROJECT/COVID-19-Disease-Trend-Analysis/powerbi/measures.dax).

---

## 2. Theme & Global Slicers (All 3 Pages)
- **Color Palette**: Primary Navy `#1D4E89`, Teal `#00A896`, Amber `#F77F00`, Alert Red `#D62828`, Canvas Background `#F8FAFC`.
- **Global Slicer Panel (Top/Left synced across Pages 1–3)**:
  1. `DIM_DATE[full_date]` (Between / Date Range)
  2. `DIM_REGION_FACILITY[region_name]` (Dropdown)
  3. `DIM_PATHOGEN_VARIANT[disease_name]` (Tile / Dropdown)
  4. `DIM_PATIENT_COHORT[age_group]` (Dropdown)
  5. `DIM_VACCINATION_STATUS[vaccination_tier]` (Dropdown)
  6. `DIM_REGION_FACILITY[urban_rural_tier]` (Dropdown)

---

## 3. Three-Page Dashboard Layout

### Page 1: Executive Overview
- **Top Row (4 KPI Cards)**:
  1. `Total Confirmed Cases` (with `MoM Case Growth %` callout)
  2. `Hospitalization Rate %`
  3. `Resolved Case Fatality Rate (CFR %)`
  4. `Test Positivity Rate %`
- **Main Visual (Trend Chart)**: Line & Clustered Column Chart — Axis: `DIM_DATE[Calendar Hierarchy]` (drillable Year -> Quarter -> Month); Bars: `Total Confirmed Cases`; Line: `7-Day Rolling Avg Cases` & secondary axis `Test Positivity Rate %`.
- **Bottom Row (3 Breakdown Charts)**:
  1. Stacked Bar Chart: `Total Confirmed Cases` by `DIM_PATHOGEN_VARIANT[Pathogen Hierarchy]` (supports drill-down Disease -> Variant).
  2. Clustered Bar Chart: `Incidence per 100k Population` by `DIM_REGION_FACILITY[region_name]`.
  3. Donut Chart: `Total Confirmed Cases` by `FACT_DISEASE_CASES[case_status]`.

### Page 2: Performance & Drivers
- **Top Left**: Clustered Column Chart — `Hospitalization Rate %` and `Resolved Case Fatality Rate (CFR %)` by `DIM_VACCINATION_STATUS[vaccination_tier]`.
- **Top Right**: Combo Chart — `Hospitalization Rate %` (Line) and `Avg Length of Stay (Days)` (Bars) by `DIM_PATIENT_COHORT[age_group]`.
- **Bottom Left**: Horizontal Ranking Bar Chart — Top/Bottom Sentinel Facilities (`DIM_REGION_FACILITY[facility_name]`) ranked by `Test Positivity Rate %` and `Avg ICU Occupancy %`.
- **Bottom Right**: Driver Matrix — Rows: `DIM_PATIENT_COHORT[comorbidity_tier]`, Columns: `DIM_VACCINATION_STATUS[vaccination_tier]`, Values: `Hospitalization Rate %` with conditional red-yellow-green formatting.

### Page 3: Segments & Details
- **Top Left**: Histogram / Column Distribution of `FACT_DISEASE_CASES[length_of_stay_days]` (binned by 3-day intervals) split by `is_icu_admitted`.
- **Top Right**: Treemap / Clustered Bar — `Total Confirmed Cases` and `Hospitalization Rate %` by `FACT_DISEASE_CASES[transmission_channel]` and `DIM_REGION_FACILITY[urban_rural_tier]`.
- **Bottom (Full Width)**: Drillable Detail Table (`case_id`, `report_date`, `region_name`, `facility_name`, `disease_name`, `variant_name`, `age_group`, `vaccination_tier`, `case_status`, `symptom_severity_score`, `viral_load_ct`, `length_of_stay_days`, `treatment_cost_usd`).
- **Footer Disclaimer**: *"Source: Synthetic ANPHSN Surveillance Dataset (2024–2025). Analytics only — not medical advice."*

---

## 4. Save & Export
Save the workbook as `powerbi/COVID_19_Disease_Trend_Dashboard.pbix` and export screenshots to `docs/screenshots/` for your final presentation.
