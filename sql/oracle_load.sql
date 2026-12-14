-- ============================================================================
-- Oracle Database Data Loading & Verification Script
-- Project: COVID-19 & Respiratory Disease Trend Analysis
-- Target Schema: ANPHSN Surveillance Star Schema (sql/oracle_schema.sql)
-- ============================================================================

-- Note: Execute sql/oracle_schema.sql first before loading data.
-- Cleaned CSVs reside in: data/clean/
--   1. dim_date.csv               -> DIM_DATE
--   2. dim_region_facility.csv    -> DIM_REGION_FACILITY
--   3. dim_pathogen_variant.csv   -> DIM_PATHOGEN_VARIANT
--   4. dim_patient_cohort.csv     -> DIM_PATIENT_COHORT
--   5. dim_vaccination_status.csv -> DIM_VACCINATION_STATUS
--   6. fact_disease_cases.csv     -> FACT_DISEASE_CASES
--   7. fact_daily_testing.csv     -> FACT_DAILY_TESTING

-- ============================================================================
-- OPTION A: SQLcl (Oracle SQL Developer CLI) Direct CSV Load Commands
-- Run inside SQLcl connected to your target Oracle PDB/Schema:
-- ============================================================================
/*
SET LOADFORMAT DELIMITED
SET LOAD COLUMN_NAMES ON
SET LOAD DATE_FORMAT YYYY-MM-DD

LOAD DIM_DATE               data/clean/dim_date.csv
LOAD DIM_REGION_FACILITY    data/clean/dim_region_facility.csv
LOAD DIM_PATHOGEN_VARIANT   data/clean/dim_pathogen_variant.csv
LOAD DIM_PATIENT_COHORT     data/clean/dim_patient_cohort.csv
LOAD DIM_VACCINATION_STATUS data/clean/dim_vaccination_status.csv
LOAD FACT_DISEASE_CASES     data/clean/fact_disease_cases.csv
LOAD FACT_DAILY_TESTING     data/clean/fact_daily_testing.csv
COMMIT;
*/

-- ============================================================================
-- OPTION B: Oracle SQL*Loader Control File Example (fact_disease_cases.ctl)
-- Invoke from OS shell: sqlldr userid=user/pass@orclpdb control=fact_disease_cases.ctl
-- ============================================================================
/*
OPTIONS (SKIP=1, ERRORS=50, DIRECT=TRUE)
LOAD DATA
INFILE 'data/clean/fact_disease_cases.csv'
BADFILE 'fact_disease_cases.bad'
DISCARDFILE 'fact_disease_cases.dsc'
INTO TABLE FACT_DISEASE_CASES
APPEND
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    case_id                 CHAR,
    report_date_key         INTEGER EXTERNAL,
    onset_date_key          INTEGER EXTERNAL,
    outcome_date_key        INTEGER EXTERNAL "NULLIF(:outcome_date_key, '')",
    report_date             DATE "YYYY-MM-DD",
    onset_date              DATE "YYYY-MM-DD",
    outcome_date            DATE "YYYY-MM-DD" "NULLIF(:outcome_date, '')",
    facility_id             CHAR,
    variant_id              CHAR,
    cohort_id               CHAR,
    vax_status_id           CHAR,
    transmission_channel    CHAR,
    case_status             CHAR,
    symptom_severity_score  DECIMAL EXTERNAL "NULLIF(:symptom_severity_score, '')",
    viral_load_ct           DECIMAL EXTERNAL "NULLIF(:viral_load_ct, '')",
    is_hospitalized         INTEGER EXTERNAL,
    is_icu_admitted         INTEGER EXTERNAL,
    is_deceased             INTEGER EXTERNAL,
    length_of_stay_days     DECIMAL EXTERNAL "NULLIF(:length_of_stay_days, '')",
    recovery_days           DECIMAL EXTERNAL "NULLIF(:recovery_days, '')",
    treatment_cost_usd      DECIMAL EXTERNAL "NULLIF(:treatment_cost_usd, '')"
)
*/

-- ============================================================================
-- OPTION C: Sample Reference Dimension Seed & Validation Checks
-- ============================================================================
-- Example single-row Oracle INSERT demonstrating date conversion:
/*
INSERT INTO DIM_DATE (
    date_key, full_date, year, quarter, month_num, month_name,
    week_of_year, day_of_week, is_weekend, epi_season
) VALUES (
    20240101, TO_DATE('2024-01-01', 'YYYY-MM-DD'), 2024, '2024-Q1',
    1, 'January', 1, 'Monday', 0, 'Winter Surge'
);
*/

-- Post-Load Row Count Verification Query
SELECT 'DIM_DATE'               AS table_name, COUNT(*) AS row_count FROM DIM_DATE
UNION ALL
SELECT 'DIM_REGION_FACILITY'    AS table_name, COUNT(*) AS row_count FROM DIM_REGION_FACILITY
UNION ALL
SELECT 'DIM_PATHOGEN_VARIANT'   AS table_name, COUNT(*) AS row_count FROM DIM_PATHOGEN_VARIANT
UNION ALL
SELECT 'DIM_PATIENT_COHORT'     AS table_name, COUNT(*) AS row_count FROM DIM_PATIENT_COHORT
UNION ALL
SELECT 'DIM_VACCINATION_STATUS' AS table_name, COUNT(*) AS row_count FROM DIM_VACCINATION_STATUS
UNION ALL
SELECT 'FACT_DISEASE_CASES'     AS table_name, COUNT(*) AS row_count FROM FACT_DISEASE_CASES
UNION ALL
SELECT 'FACT_DAILY_TESTING'     AS table_name, COUNT(*) AS row_count FROM FACT_DAILY_TESTING;

-- Post-Load Referential Integrity & Domain Audit
SELECT
    COUNT(*) AS total_cases,
    SUM(CASE WHEN outcome_date IS NULL THEN 1 ELSE 0 END) AS unresolved_or_null_outcome_cases,
    SUM(CASE WHEN is_hospitalized = 0 AND length_of_stay_days IS NULL THEN 1 ELSE 0 END) AS valid_null_los_outpatient
FROM FACT_DISEASE_CASES;
