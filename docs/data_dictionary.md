# Data Dictionary: COVID-19 & Respiratory Disease Trend Analysis

> Machine-readable version available at [`docs/data_dictionary.csv`](file:///C:/Users/Aakash/OneDrive/Documents/HCL_PROJECT/COVID-19-Disease-Trend-Analysis/docs/data_dictionary.csv).

## Key Naming & Business Rules
1. **Primary Keys (PK)**: `date_key` (`DIM_DATE`), `facility_id` (`DIM_REGION_FACILITY`), `variant_id` (`DIM_PATHOGEN_VARIANT`), `cohort_id` (`DIM_PATIENT_COHORT`), `vax_status_id` (`DIM_VACCINATION_STATUS`), `case_id` (`FACT_DISEASE_CASES`), `testing_log_id` (`FACT_DAILY_TESTING`).
2. **Foreign Keys (FK)**: All fact foreign keys are strictly enforced during `scripts/clean_data.py` and in `sql/oracle_schema.sql`. Orphan rows are quarantined into `data/clean/quarantined_*.csv` rather than silently discarded.
3. **Legitimate NULL Semantics**:
   - `length_of_stay_days` is legitimately `NULL` when `is_hospitalized = 0` or `case_status = 'Hospitalized_Active'`. Never replace with `0`.
   - `outcome_date`, `outcome_date_key`, and `recovery_days` are legitimately `NULL` when `case_status IN ('Hospitalized_Active', 'Home_Isolation_Active', 'Lost_to_Followup')`.
4. **CFR Denominator Rule**: Case Fatality Rate (`CFR %`) divides `COUNT(case_status = 'Deceased')` by `COUNT(case_status IN ('Recovered', 'Deceased'))` so open cases do not artificially depress CFR.

---

## 1. `DIM_DATE` (`dim_date.csv`)
| Table Name | Column Name | Data Type | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `DIM_DATE` | `date_key` | `NUMBER(8)` | Primary key in `YYYYMMDD` format | `20240115` | NOT NULL, unique 8-digit integer |
| `DIM_DATE` | `full_date` | `DATE` | ISO calendar date | `2024-01-15` | NOT NULL, `2023-12-01` to `2026-01-31` |
| `DIM_DATE` | `year` | `NUMBER(4)` | Calendar year | `2024` | NOT NULL, `BETWEEN 2023 AND 2026` |
| `DIM_DATE` | `quarter` | `VARCHAR2(7)` | Year-quarter label | `2024-Q1` | NOT NULL, `YYYY-Q[1-4]` |
| `DIM_DATE` | `month_num` | `NUMBER(2)` | Calendar month (1–12) | `1` | NOT NULL, `BETWEEN 1 AND 12` |
| `DIM_DATE` | `month_name` | `VARCHAR2(15)` | Full English month name | `January` | NOT NULL |
| `DIM_DATE` | `week_of_year` | `NUMBER(2)` | ISO week number (1–53) | `3` | NOT NULL, `BETWEEN 1 AND 53` |
| `DIM_DATE` | `day_of_week` | `VARCHAR2(10)` | Day name | `Monday` | NOT NULL |
| `DIM_DATE` | `is_weekend` | `NUMBER(1)` | Weekend flag (1=Sat/Sun, 0=Weekday) | `0` | NOT NULL, `IN (0, 1)` |
| `DIM_DATE` | `epi_season` | `VARCHAR2(25)` | Respiratory season bucket | `Winter Surge` | NOT NULL, 4 canonical seasons |

---

## 2. `DIM_REGION_FACILITY` (`dim_region_facility.csv`)
| Table Name | Column Name | Data Type | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `DIM_REGION_FACILITY` | `facility_id` | `VARCHAR2(10)` | Primary key of sentinel facility | `FAC-001` | PK, NOT NULL, `FAC-###` |
| `DIM_REGION_FACILITY` | `facility_name` | `VARCHAR2(100)` | Official facility name | `North Metro Tertiary Hospital` | NOT NULL |
| `DIM_REGION_FACILITY` | `facility_type` | `VARCHAR2(50)` | Clinical facility tier | `Tertiary Hospital` | NOT NULL |
| `DIM_REGION_FACILITY` | `region_name` | `VARCHAR2(30)` | Surveillance region | `North` | NOT NULL, 6 regions |
| `DIM_REGION_FACILITY` | `state_province` | `VARCHAR2(40)` | Administrative province | `Northern Province` | NOT NULL |
| `DIM_REGION_FACILITY` | `urban_rural_tier` | `VARCHAR2(20)` | Urbanicity classification | `Metro` | `IN ('Metro','Urban','Semi-Urban','Rural')` |
| `DIM_REGION_FACILITY` | `catchment_population` | `NUMBER(10)` | Estimated catchment residents | `378000` | `> 0` |
| `DIM_REGION_FACILITY` | `icu_bed_capacity` | `NUMBER(5)` | Staffed ICU bed count | `72` | `> 0` |
| `DIM_REGION_FACILITY` | `lead_epidemiologist` | `VARCHAR2(60)` | Assigned surveillance lead | `Dr. Elena Rostova` | NOT NULL |

---

## 3. `DIM_PATHOGEN_VARIANT` (`dim_pathogen_variant.csv`)
| Table Name | Column Name | Data Type | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `DIM_PATHOGEN_VARIANT` | `variant_id` | `VARCHAR2(10)` | Primary key of pathogen/variant | `VAR-01` | PK, NOT NULL, `VAR-##` |
| `DIM_PATHOGEN_VARIANT` | `disease_name` | `VARCHAR2(30)` | Disease group | `COVID-19` | `IN ('COVID-19','Influenza-A','RSV')` |
| `DIM_PATHOGEN_VARIANT` | `variant_name` | `VARCHAR2(40)` | Strain/subvariant name | `Omicron JN.1` | NOT NULL |
| `DIM_PATHOGEN_VARIANT` | `variant_lineage` | `VARCHAR2(30)` | Standardized lineage code | `JN.1` | NOT NULL |
| `DIM_PATHOGEN_VARIANT` | `transmissibility_index` | `NUMBER(5,2)` | Relative spread index | `1.18` | `> 0` |
| `DIM_PATHOGEN_VARIANT` | `severity_weight` | `NUMBER(5,2)` | Relative clinical severity index | `1.05` | `> 0` |
| `DIM_PATHOGEN_VARIANT` | `emergence_quarter` | `VARCHAR2(10)` | Emergence quarter | `2024-Q1` | `YYYY-Q[1-4]` |

---

## 4. `DIM_PATIENT_COHORT` (`dim_patient_cohort.csv`)
| Table Name | Column Name | Data Type | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `DIM_PATIENT_COHORT` | `cohort_id` | `VARCHAR2(10)` | Primary key of anonymized cohort | `COH-001` | PK, NOT NULL, `COH-###` |
| `DIM_PATIENT_COHORT` | `age_group` | `VARCHAR2(15)` | Standardized age bracket | `65+` | `IN ('0-17','18-34','35-49','50-64','65+')` |
| `DIM_PATIENT_COHORT` | `biological_sex` | `VARCHAR2(25)` | Biological sex (equity monitoring only) | `Female` | `IN ('Female','Male','Other/Not Specified')` |
| `DIM_PATIENT_COHORT` | `comorbidity_tier` | `VARCHAR2(25)` | Chronic comorbidity count tier | `High (3+)` | `IN ('None','Moderate (1-2)','High (3+)')` |
| `DIM_PATIENT_COHORT` | `risk_score_band` | `VARCHAR2(15)` | Composite cohort vulnerability band | `Critical` | `IN ('Low','Medium','High','Critical')` |
| `DIM_PATIENT_COHORT` | `socioeconomic_index` | `VARCHAR2(35)` | Area healthcare access tier | `Tier 1 - High Access` | NOT NULL |

---

## 5. `DIM_VACCINATION_STATUS` (`dim_vaccination_status.csv`)
| Table Name | Column Name | Data Type | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `DIM_VACCINATION_STATUS` | `vax_status_id` | `VARCHAR2(10)` | Primary key of immunization status | `VAX-04` | PK, NOT NULL, `VAX-##` |
| `DIM_VACCINATION_STATUS` | `vaccination_tier` | `VARCHAR2(25)` | Immunization tier label | `Boosted` | `IN ('Unvaccinated','Partial','Fully Vaccinated','Boosted')` |
| `DIM_VACCINATION_STATUS` | `doses_received` | `NUMBER(2)` | Standardized dose count | `3` | `BETWEEN 0 AND 5` |
| `DIM_VACCINATION_STATUS` | `booster_flag` | `CHAR(1)` | Booster received indicator | `Y` | `IN ('Y','N')` |
| `DIM_VACCINATION_STATUS` | `protection_factor` | `NUMBER(4,2)` | Relative protection factor | `0.78` | `BETWEEN 0 AND 1` |

---

## 6. `FACT_DISEASE_CASES` (`fact_disease_cases.csv`)
| Table Name | Column Name | Data Type | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `FACT_DISEASE_CASES` | `case_id` | `VARCHAR2(15)` | Primary key of surveillance episode | `CASE-000001` | PK, NOT NULL, unique |
| `FACT_DISEASE_CASES` | `report_date_key` | `NUMBER(8)` | Role-playing FK to `DIM_DATE` | `20240115` | FK -> `DIM_DATE(date_key)`, NOT NULL |
| `FACT_DISEASE_CASES` | `onset_date_key` | `NUMBER(8)` | Role-playing FK to `DIM_DATE` | `20240112` | FK -> `DIM_DATE(date_key)`, `<= report_date_key` |
| `FACT_DISEASE_CASES` | `outcome_date_key` | `NUMBER(8)` | Role-playing FK to `DIM_DATE` | `20240124` | Nullable FK -> `DIM_DATE(date_key)` |
| `FACT_DISEASE_CASES` | `report_date` | `DATE` | ISO case report date | `2024-01-15` | NOT NULL |
| `FACT_DISEASE_CASES` | `onset_date` | `DATE` | ISO symptom onset date | `2024-01-12` | NOT NULL, `<= report_date` |
| `FACT_DISEASE_CASES` | `outcome_date` | `DATE` | ISO outcome date | `2024-01-24` | NULL if active/lost; else `>= report_date` |
| `FACT_DISEASE_CASES` | `facility_id` | `VARCHAR2(10)` | FK to `DIM_REGION_FACILITY` | `FAC-001` | FK, NOT NULL |
| `FACT_DISEASE_CASES` | `variant_id` | `VARCHAR2(10)` | FK to `DIM_PATHOGEN_VARIANT` | `VAR-01` | FK, NOT NULL |
| `FACT_DISEASE_CASES` | `cohort_id` | `VARCHAR2(10)` | FK to `DIM_PATIENT_COHORT` | `COH-012` | FK, NOT NULL |
| `FACT_DISEASE_CASES` | `vax_status_id` | `VARCHAR2(10)` | FK to `DIM_VACCINATION_STATUS` | `VAX-03` | FK, NOT NULL |
| `FACT_DISEASE_CASES` | `transmission_channel` | `VARCHAR2(30)` | Suspected exposure setting | `Household` | Standardized 6 categories incl. `Unknown` |
| `FACT_DISEASE_CASES` | `case_status` | `VARCHAR2(30)` | Clinical lifecycle status | `Recovered` | 5 canonical statuses |
| `FACT_DISEASE_CASES` | `symptom_severity_score` | `NUMBER(4,1)` | Severity index (1–10) | `6.4` | Nullable; `BETWEEN 1.0 AND 10.0` |
| `FACT_DISEASE_CASES` | `viral_load_ct` | `NUMBER(4,1)` | PCR Cycle Threshold | `21.5` | Nullable; `BETWEEN 10.0 AND 42.0` |
| `FACT_DISEASE_CASES` | `is_hospitalized` | `NUMBER(1)` | Inpatient hospitalization flag | `1` | NOT NULL, `IN (0, 1)` |
| `FACT_DISEASE_CASES` | `is_icu_admitted` | `NUMBER(1)` | ICU admission flag | `0` | NOT NULL, `IN (0, 1)` |
| `FACT_DISEASE_CASES` | `is_deceased` | `NUMBER(1)` | Mortality outcome flag | `0` | NOT NULL, `IN (0, 1)` |
| `FACT_DISEASE_CASES` | `length_of_stay_days` | `NUMBER(5,1)` | Inpatient stay duration (days) | `7.0` | Legitimately NULL if not hospitalized; else `> 0` |
| `FACT_DISEASE_CASES` | `recovery_days` | `NUMBER(5,1)` | Onset-to-resolution duration (days) | `12.0` | Legitimately NULL if unresolved; else `> 0` |
| `FACT_DISEASE_CASES` | `treatment_cost_usd` | `NUMBER(10,2)` | Estimated clinical episode cost (USD) | `11450.50` | Nullable; `BETWEEN 0 AND 250000` |

---

## 7. `FACT_DAILY_TESTING` (`fact_daily_testing.csv`)
| Table Name | Column Name | Data Type | Description | Example Value | Validation Rule |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `FACT_DAILY_TESTING` | `testing_log_id` | `VARCHAR2(15)` | Primary key of daily testing log | `TEST-000001` | PK, NOT NULL, unique |
| `FACT_DAILY_TESTING` | `log_date_key` | `NUMBER(8)` | Role-playing FK to `DIM_DATE` | `20240115` | FK -> `DIM_DATE(date_key)`, NOT NULL |
| `FACT_DAILY_TESTING` | `log_date` | `DATE` | Calendar date of testing summary | `2024-01-15` | NOT NULL |
| `FACT_DAILY_TESTING` | `facility_id` | `VARCHAR2(10)` | FK to `DIM_REGION_FACILITY` | `FAC-001` | FK, NOT NULL |
| `FACT_DAILY_TESTING` | `variant_id` | `VARCHAR2(10)` | FK to `DIM_PATHOGEN_VARIANT` | `VAR-01` | FK, NOT NULL |
| `FACT_DAILY_TESTING` | `tests_conducted` | `NUMBER(8)` | Total diagnostic tests run | `185` | Nullable if corrupted; else `>= 0` |
| `FACT_DAILY_TESTING` | `positive_tests` | `NUMBER(8)` | Positive tests recorded | `24` | Nullable if corrupted; `0 <= positive <= conducted` |
| `FACT_DAILY_TESTING` | `icu_beds_occupied` | `NUMBER(5)` | ICU beds occupied on date | `28` | `>= 0` |
| `FACT_DAILY_TESTING` | `staff_on_duty` | `NUMBER(5)` | Clinical staff on duty | `45` | `> 0` |
