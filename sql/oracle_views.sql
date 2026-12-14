-- ============================================================================
-- Oracle Database Analytical Views
-- Project: COVID-19 & Respiratory Disease Trend Analysis
-- ============================================================================

-- 1. Enriched Case Surveillance View (joins all 5 dimensions)
CREATE OR REPLACE VIEW VW_CASE_ENRICHED AS
SELECT
    f.case_id,
    f.report_date,
    f.onset_date,
    f.outcome_date,
    d.year                                   AS report_year,
    d.quarter                                AS report_quarter,
    d.month_num                              AS report_month_num,
    d.month_name                             AS report_month_name,
    TO_CHAR(f.report_date, 'YYYY-MM')        AS report_year_month,
    d.epi_season,
    rf.facility_id,
    rf.facility_name,
    rf.region_name,
    rf.urban_rural_tier,
    rf.catchment_population,
    rf.icu_bed_capacity,
    rf.lead_epidemiologist,
    pv.variant_id,
    pv.disease_name,
    pv.variant_name,
    pv.variant_lineage,
    pc.cohort_id,
    pc.age_group,
    pc.biological_sex,
    pc.comorbidity_tier,
    pc.risk_score_band,
    vs.vax_status_id,
    vs.vaccination_tier,
    vs.doses_received,
    f.transmission_channel,
    f.case_status,
    f.symptom_severity_score,
    f.viral_load_ct,
    f.is_hospitalized,
    f.is_icu_admitted,
    f.is_deceased,
    f.length_of_stay_days,
    f.recovery_days,
    f.treatment_cost_usd
FROM FACT_DISEASE_CASES f
JOIN DIM_DATE d               ON f.report_date_key = d.date_key
JOIN DIM_REGION_FACILITY rf   ON f.facility_id     = rf.facility_id
JOIN DIM_PATHOGEN_VARIANT pv  ON f.variant_id      = pv.variant_id
JOIN DIM_PATIENT_COHORT pc    ON f.cohort_id       = pc.cohort_id
JOIN DIM_VACCINATION_STATUS vs ON f.vax_status_id  = vs.vax_status_id;

-- 2. Monthly Epidemiological Trends & Rates View
CREATE OR REPLACE VIEW VW_MONTHLY_EPI_TRENDS AS
SELECT
    TO_CHAR(f.report_date, 'YYYY-MM') AS year_month,
    d.year,
    d.month_num,
    COUNT(*)                          AS total_cases,
    SUM(f.is_hospitalized)            AS hospitalized_cases,
    SUM(f.is_icu_admitted)            AS icu_cases,
    SUM(CASE WHEN f.case_status = 'Deceased' THEN 1 ELSE 0 END) AS deceased_cases,
    SUM(CASE WHEN f.case_status IN ('Recovered', 'Deceased') THEN 1 ELSE 0 END) AS resolved_cases,
    ROUND(100 * SUM(f.is_hospitalized) / NULLIF(COUNT(*), 0), 2) AS hospitalization_rate_pct,
    ROUND(
        100 * SUM(CASE WHEN f.case_status = 'Deceased' THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN f.case_status IN ('Recovered', 'Deceased') THEN 1 ELSE 0 END), 0),
        2
    ) AS resolved_cfr_pct,
    ROUND(AVG(f.length_of_stay_days), 2) AS avg_los_days
FROM FACT_DISEASE_CASES f
JOIN DIM_DATE d ON f.report_date_key = d.date_key
GROUP BY TO_CHAR(f.report_date, 'YYYY-MM'), d.year, d.month_num;

-- 3. Facility Testing & ICU Utilization View
CREATE OR REPLACE VIEW VW_FACILITY_TESTING_KPI AS
SELECT
    rf.facility_id,
    rf.facility_name,
    rf.region_name,
    rf.urban_rural_tier,
    rf.icu_bed_capacity,
    SUM(t.tests_conducted) AS total_tests_conducted,
    SUM(t.positive_tests)  AS total_positive_tests,
    ROUND(100 * SUM(t.positive_tests) / NULLIF(SUM(t.tests_conducted), 0), 2) AS test_positivity_rate_pct,
    ROUND(AVG(t.icu_beds_occupied), 2) AS avg_icu_beds_occupied,
    ROUND(100 * AVG(t.icu_beds_occupied) / NULLIF(rf.icu_bed_capacity, 0), 2) AS avg_icu_occupancy_pct
FROM FACT_DAILY_TESTING t
JOIN DIM_REGION_FACILITY rf ON t.facility_id = rf.facility_id
GROUP BY rf.facility_id, rf.facility_name, rf.region_name, rf.urban_rural_tier, rf.icu_bed_capacity;

-- 4. Vaccination & Age Cohort Risk Stratification View
CREATE OR REPLACE VIEW VW_VAX_COHORT_RISK AS
SELECT
    pc.age_group,
    vs.vaccination_tier,
    COUNT(*) AS total_cases,
    SUM(f.is_hospitalized) AS hospitalized_cases,
    ROUND(100 * SUM(f.is_hospitalized) / NULLIF(COUNT(*), 0), 2) AS hospitalization_rate_pct,
    ROUND(
        100 * SUM(CASE WHEN f.case_status = 'Deceased' THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN f.case_status IN ('Recovered', 'Deceased') THEN 1 ELSE 0 END), 0),
        2
    ) AS resolved_cfr_pct,
    ROUND(AVG(f.symptom_severity_score), 2) AS avg_severity_score
FROM FACT_DISEASE_CASES f
JOIN DIM_PATIENT_COHORT pc     ON f.cohort_id     = pc.cohort_id
JOIN DIM_VACCINATION_STATUS vs ON f.vax_status_id = vs.vax_status_id
GROUP BY pc.age_group, vs.vaccination_tier;
