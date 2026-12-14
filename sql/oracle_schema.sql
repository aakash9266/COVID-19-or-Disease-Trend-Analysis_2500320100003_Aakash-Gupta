-- ============================================================================
-- Oracle Database Star Schema DDL
-- Project: COVID-19 & Respiratory Disease Trend Analysis
-- Compatible with Oracle Database 19c / 21c+
-- ============================================================================

-- Drop tables in dependency order if re-running cleanly
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE FACT_DAILY_TESTING CASCADE CONSTRAINTS';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE FACT_DISEASE_CASES CASCADE CONSTRAINTS';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE DIM_VACCINATION_STATUS CASCADE CONSTRAINTS';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE DIM_PATIENT_COHORT CASCADE CONSTRAINTS';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE DIM_PATHOGEN_VARIANT CASCADE CONSTRAINTS';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE DIM_REGION_FACILITY CASCADE CONSTRAINTS';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE DIM_DATE CASCADE CONSTRAINTS';
EXCEPTION WHEN OTHERS THEN NULL;
END;
/

-- ============================================================================
-- 1. DIMENSION TABLES
-- ============================================================================

CREATE TABLE DIM_DATE (
    date_key      NUMBER(8)     NOT NULL,
    full_date     DATE          NOT NULL,
    year          NUMBER(4)     NOT NULL,
    quarter       VARCHAR2(7)   NOT NULL,
    month_num     NUMBER(2)     NOT NULL,
    month_name    VARCHAR2(15)  NOT NULL,
    week_of_year  NUMBER(2)     NOT NULL,
    day_of_week   VARCHAR2(10)  NOT NULL,
    is_weekend    NUMBER(1)     NOT NULL,
    epi_season    VARCHAR2(25)  NOT NULL,
    CONSTRAINT PK_DIM_DATE PRIMARY KEY (date_key),
    CONSTRAINT UQ_DIM_DATE_FULL UNIQUE (full_date),
    CONSTRAINT CHK_DIM_DATE_MONTH CHECK (month_num BETWEEN 1 AND 12),
    CONSTRAINT CHK_DIM_DATE_WEEK CHECK (week_of_year BETWEEN 1 AND 53),
    CONSTRAINT CHK_DIM_DATE_WKND CHECK (is_weekend IN (0, 1)),
    CONSTRAINT CHK_DIM_DATE_SEASON CHECK (
        epi_season IN ('Winter Surge', 'Spring Transition', 'Summer Lull', 'Autumn Wave')
    )
);

CREATE TABLE DIM_REGION_FACILITY (
    facility_id           VARCHAR2(10)   NOT NULL,
    facility_name         VARCHAR2(100)  NOT NULL,
    facility_type         VARCHAR2(50)   NOT NULL,
    region_name           VARCHAR2(30)   NOT NULL,
    state_province        VARCHAR2(40)   NOT NULL,
    urban_rural_tier      VARCHAR2(20)   NOT NULL,
    catchment_population  NUMBER(10)     NOT NULL,
    icu_bed_capacity      NUMBER(5)      NOT NULL,
    lead_epidemiologist   VARCHAR2(60)   NOT NULL,
    CONSTRAINT PK_DIM_FACILITY PRIMARY KEY (facility_id),
    CONSTRAINT CHK_FAC_TIER CHECK (
        urban_rural_tier IN ('Metro', 'Urban', 'Semi-Urban', 'Rural')
    ),
    CONSTRAINT CHK_FAC_POP CHECK (catchment_population > 0),
    CONSTRAINT CHK_FAC_ICU CHECK (icu_bed_capacity > 0)
);

CREATE TABLE DIM_PATHOGEN_VARIANT (
    variant_id              VARCHAR2(10)  NOT NULL,
    disease_name            VARCHAR2(30)  NOT NULL,
    variant_name            VARCHAR2(40)  NOT NULL,
    variant_lineage         VARCHAR2(30)  NOT NULL,
    transmissibility_index  NUMBER(5, 2)  NOT NULL,
    severity_weight         NUMBER(5, 2)  NOT NULL,
    emergence_quarter       VARCHAR2(10)  NOT NULL,
    CONSTRAINT PK_DIM_VARIANT PRIMARY KEY (variant_id),
    CONSTRAINT CHK_VAR_DISEASE CHECK (disease_name IN ('COVID-19', 'Influenza-A', 'RSV')),
    CONSTRAINT CHK_VAR_TRANS CHECK (transmissibility_index > 0),
    CONSTRAINT CHK_VAR_SEV CHECK (severity_weight > 0)
);

CREATE TABLE DIM_PATIENT_COHORT (
    cohort_id            VARCHAR2(10)  NOT NULL,
    age_group            VARCHAR2(15)  NOT NULL,
    biological_sex       VARCHAR2(25)  NOT NULL,
    comorbidity_tier     VARCHAR2(25)  NOT NULL,
    risk_score_band      VARCHAR2(15)  NOT NULL,
    socioeconomic_index  VARCHAR2(35)  NOT NULL,
    CONSTRAINT PK_DIM_COHORT PRIMARY KEY (cohort_id),
    CONSTRAINT CHK_COH_AGE CHECK (age_group IN ('0-17', '18-34', '35-49', '50-64', '65+')),
    CONSTRAINT CHK_COH_SEX CHECK (biological_sex IN ('Female', 'Male', 'Other/Not Specified')),
    CONSTRAINT CHK_COH_COMORB CHECK (comorbidity_tier IN ('None', 'Moderate (1-2)', 'High (3+)')),
    CONSTRAINT CHK_COH_RISK CHECK (risk_score_band IN ('Low', 'Medium', 'High', 'Critical'))
);

CREATE TABLE DIM_VACCINATION_STATUS (
    vax_status_id      VARCHAR2(10)  NOT NULL,
    vaccination_tier   VARCHAR2(25)  NOT NULL,
    doses_received     NUMBER(2)     NOT NULL,
    booster_flag       CHAR(1)       NOT NULL,
    protection_factor  NUMBER(4, 2)  NOT NULL,
    CONSTRAINT PK_DIM_VAX PRIMARY KEY (vax_status_id),
    CONSTRAINT CHK_VAX_TIER CHECK (
        vaccination_tier IN ('Unvaccinated', 'Partial', 'Fully Vaccinated', 'Boosted')
    ),
    CONSTRAINT CHK_VAX_DOSES CHECK (doses_received BETWEEN 0 AND 5),
    CONSTRAINT CHK_VAX_BOOST CHECK (booster_flag IN ('Y', 'N')),
    CONSTRAINT CHK_VAX_PROT CHECK (protection_factor BETWEEN 0 AND 1)
);

-- ============================================================================
-- 2. FACT TABLES
-- ============================================================================

CREATE TABLE FACT_DISEASE_CASES (
    case_id                 VARCHAR2(15)  NOT NULL,
    report_date_key         NUMBER(8)     NOT NULL,
    onset_date_key          NUMBER(8)     NOT NULL,
    outcome_date_key        NUMBER(8)     NULL,
    report_date             DATE          NOT NULL,
    onset_date              DATE          NOT NULL,
    outcome_date            DATE          NULL,
    facility_id             VARCHAR2(10)  NOT NULL,
    variant_id              VARCHAR2(10)  NOT NULL,
    cohort_id               VARCHAR2(10)  NOT NULL,
    vax_status_id           VARCHAR2(10)  NOT NULL,
    transmission_channel    VARCHAR2(30)  NOT NULL,
    case_status             VARCHAR2(30)  NOT NULL,
    symptom_severity_score  NUMBER(4, 1)  NULL,
    viral_load_ct           NUMBER(4, 1)  NULL,
    is_hospitalized         NUMBER(1)     NOT NULL,
    is_icu_admitted         NUMBER(1)     NOT NULL,
    is_deceased             NUMBER(1)     NOT NULL,
    length_of_stay_days     NUMBER(5, 1)  NULL,
    recovery_days           NUMBER(5, 1)  NULL,
    treatment_cost_usd      NUMBER(10, 2) NULL,
    CONSTRAINT PK_FACT_CASES PRIMARY KEY (case_id),
    CONSTRAINT FK_CASE_RPT_DATE FOREIGN KEY (report_date_key) REFERENCES DIM_DATE (date_key),
    CONSTRAINT FK_CASE_ONS_DATE FOREIGN KEY (onset_date_key)  REFERENCES DIM_DATE (date_key),
    CONSTRAINT FK_CASE_OUT_DATE FOREIGN KEY (outcome_date_key) REFERENCES DIM_DATE (date_key),
    CONSTRAINT FK_CASE_FACILITY FOREIGN KEY (facility_id)     REFERENCES DIM_REGION_FACILITY (facility_id),
    CONSTRAINT FK_CASE_VARIANT  FOREIGN KEY (variant_id)      REFERENCES DIM_PATHOGEN_VARIANT (variant_id),
    CONSTRAINT FK_CASE_COHORT   FOREIGN KEY (cohort_id)       REFERENCES DIM_PATIENT_COHORT (cohort_id),
    CONSTRAINT FK_CASE_VAX      FOREIGN KEY (vax_status_id)   REFERENCES DIM_VACCINATION_STATUS (vax_status_id),
    CONSTRAINT CHK_CASE_CHANNEL CHECK (
        transmission_channel IN (
            'Household', 'Workplace/School', 'Community/Transit',
            'Healthcare-Associated', 'Travel-Imported', 'Unknown'
        )
    ),
    CONSTRAINT CHK_CASE_STATUS CHECK (
        case_status IN (
            'Recovered', 'Deceased', 'Hospitalized_Active',
            'Home_Isolation_Active', 'Lost_to_Followup'
        )
    ),
    CONSTRAINT CHK_CASE_SEV CHECK (symptom_severity_score IS NULL OR symptom_severity_score BETWEEN 1.0 AND 10.0),
    CONSTRAINT CHK_CASE_CT CHECK (viral_load_ct IS NULL OR viral_load_ct BETWEEN 10.0 AND 42.0),
    CONSTRAINT CHK_CASE_HOSP CHECK (is_hospitalized IN (0, 1)),
    CONSTRAINT CHK_CASE_ICU CHECK (is_icu_admitted IN (0, 1)),
    CONSTRAINT CHK_CASE_DEC CHECK (is_deceased IN (0, 1)),
    CONSTRAINT CHK_CASE_LOS CHECK (length_of_stay_days IS NULL OR length_of_stay_days > 0),
    CONSTRAINT CHK_CASE_REC CHECK (recovery_days IS NULL OR recovery_days > 0),
    CONSTRAINT CHK_CASE_COST CHECK (treatment_cost_usd IS NULL OR (treatment_cost_usd >= 0 AND treatment_cost_usd <= 250000)),
    CONSTRAINT CHK_CASE_DATES CHECK (onset_date <= report_date AND (outcome_date IS NULL OR outcome_date >= report_date))
);

CREATE TABLE FACT_DAILY_TESTING (
    testing_log_id     VARCHAR2(15)  NOT NULL,
    log_date_key       NUMBER(8)     NOT NULL,
    log_date           DATE          NOT NULL,
    facility_id        VARCHAR2(10)  NOT NULL,
    variant_id         VARCHAR2(10)  NOT NULL,
    tests_conducted    NUMBER(8)     NULL,
    positive_tests     NUMBER(8)     NULL,
    icu_beds_occupied  NUMBER(5)     NOT NULL,
    staff_on_duty      NUMBER(5)     NOT NULL,
    CONSTRAINT PK_FACT_TESTING PRIMARY KEY (testing_log_id),
    CONSTRAINT FK_TEST_DATE     FOREIGN KEY (log_date_key) REFERENCES DIM_DATE (date_key),
    CONSTRAINT FK_TEST_FACILITY FOREIGN KEY (facility_id)  REFERENCES DIM_REGION_FACILITY (facility_id),
    CONSTRAINT FK_TEST_VARIANT  FOREIGN KEY (variant_id)   REFERENCES DIM_PATHOGEN_VARIANT (variant_id),
    CONSTRAINT CHK_TEST_NEG CHECK (tests_conducted IS NULL OR tests_conducted >= 0),
    CONSTRAINT CHK_POS_VALID CHECK (
        positive_tests IS NULL OR (positive_tests >= 0 AND positive_tests <= tests_conducted)
    ),
    CONSTRAINT CHK_ICU_OCC CHECK (icu_beds_occupied >= 0),
    CONSTRAINT CHK_STAFF CHECK (staff_on_duty > 0)
);

-- ============================================================================
-- 3. INDEXES FOR ANALYTICAL PERFORMANCE
-- ============================================================================

CREATE INDEX IDX_CASE_RPT_DATE_KEY ON FACT_DISEASE_CASES (report_date_key);
CREATE INDEX IDX_CASE_FACILITY     ON FACT_DISEASE_CASES (facility_id);
CREATE INDEX IDX_CASE_VARIANT      ON FACT_DISEASE_CASES (variant_id);
CREATE INDEX IDX_CASE_COHORT       ON FACT_DISEASE_CASES (cohort_id);
CREATE INDEX IDX_CASE_VAX          ON FACT_DISEASE_CASES (vax_status_id);
CREATE INDEX IDX_CASE_STATUS       ON FACT_DISEASE_CASES (case_status);

CREATE INDEX IDX_TEST_DATE_KEY     ON FACT_DAILY_TESTING (log_date_key);
CREATE INDEX IDX_TEST_FACILITY     ON FACT_DAILY_TESTING (facility_id);
CREATE INDEX IDX_TEST_VARIANT      ON FACT_DAILY_TESTING (variant_id);
