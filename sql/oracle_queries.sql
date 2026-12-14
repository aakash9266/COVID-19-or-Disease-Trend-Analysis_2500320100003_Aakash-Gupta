-- ============================================================================
-- Oracle SQL Analytical Queries (12 Business & Epidemiological Questions)
-- Project: COVID-19 & Respiratory Disease Trend Analysis
-- Compatible with Oracle Database 19c / 21c+
-- ============================================================================

-- ----------------------------------------------------------------------------
-- Query 1 (Pattern 1: Volume by main category)
-- Business Question: What is the total case volume, hospitalization count,
--   and share of total cases across each disease and pathogen variant?
-- Explanation: Joins FACT_DISEASE_CASES with DIM_PATHOGEN_VARIANT and uses an
--   analytic SUM() OVER () window to calculate percentage share per variant.
-- Expected Output Columns: disease_name, variant_name, total_cases,
--   hospitalized_cases, case_share_pct
-- ----------------------------------------------------------------------------
SELECT
    pv.disease_name,
    pv.variant_name,
    COUNT(*) AS total_cases,
    SUM(f.is_hospitalized) AS hospitalized_cases,
    ROUND(100 * COUNT(*) / NULLIF(SUM(COUNT(*)) OVER (), 0), 2) AS case_share_pct
FROM FACT_DISEASE_CASES f
JOIN DIM_PATHOGEN_VARIANT pv ON f.variant_id = pv.variant_id
GROUP BY pv.disease_name, pv.variant_name
ORDER BY total_cases DESC;


-- ----------------------------------------------------------------------------
-- Query 2 (Pattern 2: Average and median of the key measure by segment)
-- Business Question: How do average and median hospital Length of Stay (LOS)
--   and viral load Ct vary by patient age group?
-- Explanation: Uses Oracle's native AVG() and MEDIAN() aggregate functions on
--   non-null LOS values so non-hospitalized NULLs never bias results.
-- Expected Output Columns: age_group, hospitalized_with_los, avg_los_days,
--   median_los_days, avg_viral_load_ct
-- ----------------------------------------------------------------------------
SELECT
    pc.age_group,
    COUNT(f.length_of_stay_days) AS hospitalized_with_los,
    ROUND(AVG(f.length_of_stay_days), 2) AS avg_los_days,
    ROUND(MEDIAN(f.length_of_stay_days), 2) AS median_los_days,
    ROUND(AVG(f.viral_load_ct), 2) AS avg_viral_load_ct
FROM FACT_DISEASE_CASES f
JOIN DIM_PATIENT_COHORT pc ON f.cohort_id = pc.cohort_id
GROUP BY pc.age_group
ORDER BY pc.age_group;


-- ----------------------------------------------------------------------------
-- Query 3 (Pattern 3: Primary rates by segment using CASE WHEN)
-- Business Question: How do Hospitalization Rate, ICU Admission Rate among
--   hospitalized cases, and resolved CFR compare across vaccination tiers?
-- Explanation: Uses CASE WHEN inside SUM() with NULLIF() to enforce proper
--   epidemiological denominators (CFR excludes active/lost-to-followup cases).
-- Expected Output Columns: vaccination_tier, total_cases, hosp_rate_pct,
--   icu_among_hosp_pct, resolved_cfr_pct
-- ----------------------------------------------------------------------------
SELECT
    vs.vaccination_tier,
    vs.doses_received,
    COUNT(*) AS total_cases,
    ROUND(
        100 * SUM(CASE WHEN f.is_hospitalized = 1 THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0),
        2
    ) AS hosp_rate_pct,
    ROUND(
        100 * SUM(CASE WHEN f.is_icu_admitted = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN f.is_hospitalized = 1 THEN 1 ELSE 0 END), 0),
        2
    ) AS icu_among_hosp_pct,
    ROUND(
        100 * SUM(CASE WHEN f.case_status = 'Deceased' THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN f.case_status IN ('Recovered', 'Deceased') THEN 1 ELSE 0 END), 0),
        2
    ) AS resolved_cfr_pct
FROM FACT_DISEASE_CASES f
JOIN DIM_VACCINATION_STATUS vs ON f.vax_status_id = vs.vax_status_id
GROUP BY vs.vaccination_tier, vs.doses_received
ORDER BY vs.doses_received;


-- ----------------------------------------------------------------------------
-- Query 4 (Pattern 4: Monthly trend across 24 months)
-- Business Question: How did monthly confirmed cases, hospitalizations, and
--   average symptom severity trend from Jan 2024 through Dec 2025?
-- Explanation: Role-plays DIM_DATE on report_date_key and groups chronologically.
-- Expected Output Columns: year, month_num, month_name, epi_season,
--   monthly_cases, hospitalized_cases, avg_severity
-- ----------------------------------------------------------------------------
SELECT
    d.year,
    d.month_num,
    d.month_name,
    MAX(d.epi_season) AS epi_season,
    COUNT(*) AS monthly_cases,
    SUM(f.is_hospitalized) AS hospitalized_cases,
    ROUND(AVG(f.symptom_severity_score), 2) AS avg_severity
FROM FACT_DISEASE_CASES f
JOIN DIM_DATE d ON f.report_date_key = d.date_key
GROUP BY d.year, d.month_num, d.month_name
ORDER BY d.year, d.month_num;


-- ----------------------------------------------------------------------------
-- Query 5 (Pattern 5: Top N and Bottom N entities using RANK() / ROW_NUMBER())
-- Business Question: Which 5 sentinel facilities had the highest Test Positivity
--   Rate overall, and how does each facility rank within its region?
-- Explanation: Aggregates FACT_DAILY_TESTING in a CTE and applies RANK()
--   overall and ROW_NUMBER() partitioned by region_name.
-- Expected Output Columns: region_name, facility_name, total_tests,
--   positivity_rate_pct, overall_positivity_rank, regional_rank
-- ----------------------------------------------------------------------------
WITH facility_positivity AS (
    SELECT
        rf.region_name,
        rf.facility_id,
        rf.facility_name,
        SUM(t.tests_conducted) AS total_tests,
        ROUND(100 * SUM(t.positive_tests) / NULLIF(SUM(t.tests_conducted), 0), 2) AS positivity_rate_pct
    FROM FACT_DAILY_TESTING t
    JOIN DIM_REGION_FACILITY rf ON t.facility_id = rf.facility_id
    GROUP BY rf.region_name, rf.facility_id, rf.facility_name
    HAVING SUM(t.tests_conducted) > 0
),
ranked_facilities AS (
    SELECT
        region_name,
        facility_name,
        total_tests,
        positivity_rate_pct,
        RANK() OVER (ORDER BY positivity_rate_pct DESC) AS overall_positivity_rank,
        ROW_NUMBER() OVER (PARTITION BY region_name ORDER BY positivity_rate_pct DESC) AS regional_rank
    FROM facility_positivity
)
SELECT *
FROM ranked_facilities
WHERE overall_positivity_rank <= 5 OR overall_positivity_rank >= (SELECT MAX(overall_positivity_rank) - 4 FROM ranked_facilities)
ORDER BY overall_positivity_rank;


-- ----------------------------------------------------------------------------
-- Query 6 (Pattern 6: Distribution across geography & urban/rural dimension)
-- Business Question: What is the population-normalized incidence rate per
--   100,000 residents and hospitalization rate across regions and urban tiers?
-- Explanation: Uses LEFT JOIN from DIM_REGION_FACILITY to ensure every facility
--   is represented even if zero cases match a filter, computing distinct catchment population.
-- Expected Output Columns: region_name, urban_rural_tier, catchment_population,
--   total_cases, incidence_per_100k, hosp_rate_pct
-- ----------------------------------------------------------------------------
SELECT
    rf.region_name,
    rf.urban_rural_tier,
    SUM(DISTINCT rf.catchment_population) AS catchment_population,
    COUNT(f.case_id) AS total_cases,
    ROUND(100000 * COUNT(f.case_id) / NULLIF(SUM(DISTINCT rf.catchment_population), 0), 2) AS incidence_per_100k,
    ROUND(100 * SUM(NVL(f.is_hospitalized, 0)) / NULLIF(COUNT(f.case_id), 0), 2) AS hosp_rate_pct
FROM DIM_REGION_FACILITY rf
LEFT JOIN FACT_DISEASE_CASES f ON rf.facility_id = f.facility_id
GROUP BY rf.region_name, rf.urban_rural_tier
ORDER BY incidence_per_100k DESC;


-- ----------------------------------------------------------------------------
-- Query 7 (Pattern 7: Status and unresolved exception analysis)
-- Business Question: What is the breakdown of case statuses across quarters,
--   highlighting active and lost-to-followup backlogs?
-- Explanation: Groups by report_quarter and case_status with HAVING filter to
--   highlight non-trivial status buckets (>= 10 cases).
-- Expected Output Columns: quarter, case_status, case_count, avg_severity
-- ----------------------------------------------------------------------------
SELECT
    d.quarter,
    f.case_status,
    COUNT(*) AS case_count,
    ROUND(AVG(f.symptom_severity_score), 2) AS avg_severity
FROM FACT_DISEASE_CASES f
JOIN DIM_DATE d ON f.report_date_key = d.date_key
GROUP BY d.quarter, f.case_status
HAVING COUNT(*) >= 10
ORDER BY d.quarter, case_count DESC;


-- ----------------------------------------------------------------------------
-- Query 8 (Pattern 8: Risk score band & comorbidity severity analysis)
-- Business Question: How do hospitalization rate, resolved CFR, and treatment
--   cost escalate across patient risk score bands and comorbidity tiers?
-- Explanation: Aggregates FACT_DISEASE_CASES joined to DIM_PATIENT_COHORT.
-- Expected Output Columns: risk_score_band, comorbidity_tier, total_cases,
--   hosp_rate_pct, resolved_cfr_pct, avg_cost_usd
-- ----------------------------------------------------------------------------
SELECT
    pc.risk_score_band,
    pc.comorbidity_tier,
    COUNT(*) AS total_cases,
    ROUND(100 * SUM(f.is_hospitalized) / NULLIF(COUNT(*), 0), 2) AS hosp_rate_pct,
    ROUND(
        100 * SUM(CASE WHEN f.case_status = 'Deceased' THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN f.case_status IN ('Recovered', 'Deceased') THEN 1 ELSE 0 END), 0),
        2
    ) AS resolved_cfr_pct,
    ROUND(AVG(f.treatment_cost_usd), 2) AS avg_cost_usd
FROM FACT_DISEASE_CASES f
JOIN DIM_PATIENT_COHORT pc ON f.cohort_id = pc.cohort_id
GROUP BY pc.risk_score_band, pc.comorbidity_tier
ORDER BY hosp_rate_pct DESC;


-- ----------------------------------------------------------------------------
-- Query 9 (Pattern 9: Concentration analysis using CTE — Top 20% facilities)
-- Business Question: What share of total hospitalizations is concentrated in
--   the top 20% highest-volume sentinel facilities?
-- Explanation: Uses a multi-step CTE with NTILE(5) / ROW_NUMBER() to isolate
--   the top quintile of facilities by hospitalization volume.
-- Expected Output Columns: quintile_group, facility_count, hospitalized_cases,
--   share_of_total_hosp_pct
-- ----------------------------------------------------------------------------
WITH fac_hosp AS (
    SELECT
        rf.facility_id,
        rf.facility_name,
        SUM(f.is_hospitalized) AS hosp_cases
    FROM FACT_DISEASE_CASES f
    JOIN DIM_REGION_FACILITY rf ON f.facility_id = rf.facility_id
    GROUP BY rf.facility_id, rf.facility_name
),
bucketed AS (
    SELECT
        facility_id,
        hosp_cases,
        NTILE(5) OVER (ORDER BY hosp_cases DESC) AS vol_quintile
    FROM fac_hosp
)
SELECT
    CASE WHEN vol_quintile = 1 THEN 'Top 20% Facilities' ELSE 'Remaining 80% Facilities' END AS quintile_group,
    COUNT(*) AS facility_count,
    SUM(hosp_cases) AS hospitalized_cases,
    ROUND(100 * SUM(hosp_cases) / NULLIF(SUM(SUM(hosp_cases)) OVER (), 0), 2) AS share_of_total_hosp_pct
FROM bucketed
GROUP BY CASE WHEN vol_quintile = 1 THEN 'Top 20% Facilities' ELSE 'Remaining 80% Facilities' END
ORDER BY hospitalized_cases DESC;


-- ----------------------------------------------------------------------------
-- Query 10 (Pattern 10: Period-over-period growth using LAG())
-- Business Question: What is the Month-over-Month (MoM) case growth percentage
--   and absolute change across the 24-month timeline?
-- Explanation: Builds a monthly CTE and applies LAG(monthly_cases) OVER
--   chronological order to compute MoM % change safely with NULLIF().
-- Expected Output Columns: year_month, monthly_cases, prev_month_cases,
--   mom_diff, mom_growth_pct
-- ----------------------------------------------------------------------------
WITH monthly_counts AS (
    SELECT
        d.year,
        d.month_num,
        TO_CHAR(f.report_date, 'YYYY-MM') AS year_month,
        COUNT(*) AS monthly_cases
    FROM FACT_DISEASE_CASES f
    JOIN DIM_DATE d ON f.report_date_key = d.date_key
    GROUP BY d.year, d.month_num, TO_CHAR(f.report_date, 'YYYY-MM')
)
SELECT
    year_month,
    monthly_cases,
    LAG(monthly_cases) OVER (ORDER BY year, month_num) AS prev_month_cases,
    monthly_cases - LAG(monthly_cases) OVER (ORDER BY year, month_num) AS mom_diff,
    ROUND(
        100 * (monthly_cases - LAG(monthly_cases) OVER (ORDER BY year, month_num))
        / NULLIF(LAG(monthly_cases) OVER (ORDER BY year, month_num), 0),
        2
    ) AS mom_growth_pct
FROM monthly_counts
ORDER BY year, month_num;


-- ----------------------------------------------------------------------------
-- Query 11 (Pattern 11: Above-average segments using a scalar subquery)
-- Business Question: Which transmission channels exhibit a hospitalization rate
--   above the overall network average hospitalization rate?
-- Explanation: Compares each channel's hospitalization rate against a scalar
--   subquery computing the network-wide rate.
-- Expected Output Columns: transmission_channel, total_cases,
--   channel_hosp_rate_pct, network_avg_hosp_rate_pct
-- ----------------------------------------------------------------------------
SELECT
    f.transmission_channel,
    COUNT(*) AS total_cases,
    ROUND(100 * SUM(f.is_hospitalized) / NULLIF(COUNT(*), 0), 2) AS channel_hosp_rate_pct,
    (
        SELECT ROUND(100 * SUM(is_hospitalized) / NULLIF(COUNT(*), 0), 2)
        FROM FACT_DISEASE_CASES
    ) AS network_avg_hosp_rate_pct
FROM FACT_DISEASE_CASES f
GROUP BY f.transmission_channel
HAVING (100 * SUM(f.is_hospitalized) / NULLIF(COUNT(*), 0)) > (
    SELECT 100 * SUM(is_hospitalized) / NULLIF(COUNT(*), 0)
    FROM FACT_DISEASE_CASES
)
ORDER BY channel_hosp_rate_pct DESC;


-- ----------------------------------------------------------------------------
-- Query 12 (Pattern 12: Lifecycle & Cohort turnaround time analysis)
-- Business Question: What is the average onset-to-report delay and onset-to-
--   resolution recovery duration across urban/rural tiers and seasons?
-- Explanation: Joins FACT_DISEASE_CASES with DIM_REGION_FACILITY and role-played
--   onset_date_key in DIM_DATE to measure surveillance reporting speed.
-- Expected Output Columns: urban_rural_tier, epi_season, resolved_cases,
--   avg_reporting_lag_days, avg_recovery_days
-- ----------------------------------------------------------------------------
SELECT
    rf.urban_rural_tier,
    d_ons.epi_season,
    COUNT(f.recovery_days) AS resolved_cases,
    ROUND(AVG(f.report_date - f.onset_date), 2) AS avg_reporting_lag_days,
    ROUND(AVG(f.recovery_days), 2) AS avg_recovery_days
FROM FACT_DISEASE_CASES f
JOIN DIM_REGION_FACILITY rf ON f.facility_id    = rf.facility_id
JOIN DIM_DATE d_ons         ON f.onset_date_key = d_ons.date_key
GROUP BY rf.urban_rural_tier, d_ons.epi_season
ORDER BY rf.urban_rural_tier, avg_reporting_lag_days DESC;
