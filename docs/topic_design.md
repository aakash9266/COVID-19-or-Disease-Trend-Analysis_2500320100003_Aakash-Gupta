# Topic Intake and Domain Design: COVID-19 & Respiratory Disease Trend Analysis

## 1. Organization & Analytical Context
- **Organization**: **Aegis National Public Health Surveillance Network (ANPHSN)** (fictional multi-region public health surveillance consortium).
- **Context**: Following the transition of SARS-CoV-2 into endemic/seasonal circulation alongside co-circulating respiratory pathogens (Influenza-A and RSV), ANPHSN monitors laboratory-confirmed cases, daily diagnostic testing volume, and hospital/ICU capacity across **6 geographic regions** and **24 sentinel healthcare facilities** over a **24-month window (January 1, 2024 – December 31, 2025)**.
- **Domain**: Healthcare / Public Health Epidemiology.
- **Appendix A Adaptation Assumption**: The prompt references Appendix A for per-topic techniques, which was omitted from the prompt text. Applying standard Healthcare & Epidemiological Disease Trend Analytics conventions, this project implements: (1) 7-day rolling moving averages, (2) incidence per 100,000 catchment population, (3) Case Fatality Rate (CFR) computed strictly over resolved outcomes, (4) Test Positivity Rate from a dedicated daily testing log grain, (5) age-group and vaccination-tier stratification, (6) hospital Length of Stay (LOS) distribution analysis, and (7) an optional clearly-labeled baseline hospitalization-association classifier handling class imbalance.

---

## 2. Primary Entity & Fact Grain
- **Primary Entity**: Reported Patient Disease Episode (`case_id`).
- **Main Fact Table Grain (`FACT_DISEASE_CASES`)**: **One row per confirmed/reported disease surveillance case** (`case_id`), capturing patient cohort attributes, pathogen variant, facility/region, vaccination tier, transmission channel, onset/report/outcome dates, viral load (Ct), clinical severity, hospitalization/ICU flags, and outcome resolution.
- **Secondary Fact Table Grain (`FACT_DAILY_TESTING`)**: **One row per sentinel facility per pathogen per report date** (`testing_log_id`), capturing daily diagnostic tests conducted, positive tests, ICU bed occupancy, and clinical staff on duty. Separating testing logs from individual case rows prevents denominator distortion when computing Test Positivity Rate and ICU Utilization.

---

## 3. Outcomes to Analyze
1. **Primary Binary Outcome (`is_hospitalized`)**: Whether the reported case required inpatient hospital admission (`1` = Yes, `0` = No).
2. **Primary Resolution Outcome (`case_status` & `is_deceased`)**: Case lifecycle status (`Recovered`, `Deceased`, `Hospitalized_Active`, `Home_Isolation_Active`, `Lost_to_Followup`), supporting **Case Fatality Rate (CFR %)** and **Recovery Rate (%)** over resolved cases (`Recovered` + `Deceased`).
3. **Secondary Clinical Outcomes**:
   - `is_icu_admitted` (`1`/`0`): Intensive care admission among hospitalized cases.
   - `length_of_stay_days`: Inpatient days from admission to discharge/outcome (legitimately `NULL` for non-hospitalized cases).
   - `recovery_days`: Days from symptom onset to resolution (legitimately `NULL` for active/unresolved or lost-to-followup cases).

---

## 4. Interconnected Data Model (7 Tables)
| Table | Role | Primary Key | Foreign Keys & Relationships |
| :--- | :--- | :--- | :--- |
| `DIM_DATE` | Time Dimension (role-playing) | `date_key` (YYYYMMDD) | Referenced by `report_date_key`, `onset_date_key`, `outcome_date_key`, `log_date_key` |
| `DIM_REGION_FACILITY` | Geography & Facility Dimension | `facility_id` | Referenced by `FACT_DISEASE_CASES` and `FACT_DAILY_TESTING` |
| `DIM_PATHOGEN_VARIANT` | Disease & Variant Lookup | `variant_id` | Referenced by `FACT_DISEASE_CASES` and `FACT_DAILY_TESTING` |
| `DIM_PATIENT_COHORT` | Anonymized Demographic & Risk Cohort | `cohort_id` | Referenced by `FACT_DISEASE_CASES` |
| `DIM_VACCINATION_STATUS` | Immunization Profile Lookup | `vax_status_id` | Referenced by `FACT_DISEASE_CASES` |
| `FACT_DISEASE_CASES` | Main Case Surveillance Fact (~15,000 rows) | `case_id` | `facility_id`, `variant_id`, `cohort_id`, `vax_status_id`, date keys |
| `FACT_DAILY_TESTING` | Daily Testing & Capacity Fact (~12,000 rows) | `testing_log_id` | `facility_id`, `variant_id`, `log_date_key` |

---

## 5. Slicing Dimensions
1. **Time**: Year (`2024`, `2025`), Quarter (`Q1`–`Q4`), Month, Epi-Week, Epidemiological Season (`Winter Surge`, `Spring Transition`, `Summer Lull`, `Autumn Wave`).
2. **Category**: Disease (`COVID-19`, `Influenza-A`, `RSV`), Variant (`Omicron JN.1`, `Omicron KP.2`, `Omicron XEC`, `Influenza H1N1`, `Influenza H3N2`, `RSV-A/B`), Case Status.
3. **Geography / Channel**: Region (`North`, `South`, `East`, `West`, `Central`, `Coastal`), Urban-Rural Tier (`Metro`, `Urban`, `Semi-Urban`, `Rural`), Transmission Channel (`Household`, `Workplace/School`, `Community/Transit`, `Healthcare-Associated`, `Travel-Imported`).
4. **Segment**: Age Group (`0-17`, `18-34`, `35-49`, `50-64`, `65+`), Comorbidity Tier (`None`, `Moderate (1-2)`, `High (3+)`), Vaccination Tier (`Unvaccinated`, `Partial`, `Fully Vaccinated`, `Boosted`).
5. **People**: Facility Lead Epidemiologist (`lead_epidemiologist`) for operational accountability, and Biological Sex (`Female`, `Male`, `Other/Prefer Not to Say`) strictly for fairness/equity monitoring.

---

## 6. Realistic Outcome Drivers, Seasonality & Noise
1. **Epidemiological Seasonality & Variant Replacement**: Strong winter peaks (Jan–Feb 2024, Dec 2024–Feb 2025, Nov–Dec 2025) and a secondary late-summer wave (Jul–Aug). COVID-19 variants transition sequentially (`Omicron JN.1` -> `Omicron KP.2` -> `Omicron XEC`), while Influenza-A and RSV spike sharply in winter months.
2. **Age & Comorbidity Risk**: Patients in `65+` and `50-64` cohorts or with `High (3+)` comorbidities carry substantially elevated hospitalization and fatality log-odds and longer hospital LOS.
3. **Vaccination Protection**: `Boosted` and `Fully Vaccinated` cohorts experience ~55–72% lower hospitalization probability and lower severity scores compared to `Unvaccinated` cohorts.
4. **Viral Load (Ct) & Variant Severity**: Lower PCR Cycle Threshold (`viral_load_ct`, indicating higher viral load) and higher variant `severity_weight` increase ICU admission and LOS.
5. **Transmission Setting & Rural Access**: `Healthcare-Associated` infections correlate with frail/older cohorts; `Rural` facilities exhibit longer reporting delays and slightly higher CFR under high ICU load.
6. **Stochastic Noise & Outcome Imbalance**: Random Gaussian and logistic noise ensures non-deterministic outcomes, preserving realistic imbalance (~14% hospitalized, ~3.5% ICU, ~1.8% deceased, ~5% unresolved/active).

---

## 7. Key Performance Indicators (KPIs)
| # | KPI Name | Formula | Numerator | Denominator | Period |
| :- | :--- | :--- | :--- | :--- | :--- |
| 1 | **Total Confirmed Cases** | `COUNT(case_id)` | Valid cleaned cases | N/A (Count) | Selected filter window / Monthly |
| 2 | **7-Day Rolling Daily Cases** | `AVG(daily_cases) OVER 7 days` | Sum of cases in `[t-6, t]` | `7` days | Daily |
| 3 | **Hospitalization Rate (%)** | `(Hospitalized / Total Cases) * 100` | `COUNT(is_hospitalized = 1)` | `COUNT(case_id)` | Selected period / Monthly |
| 4 | **Case Fatality Rate (CFR %)** | `(Deceased / Resolved Cases) * 100` | `COUNT(case_status = 'Deceased')` | `COUNT(case_status IN ('Recovered','Deceased'))` | Selected period / Monthly |
| 5 | **ICU Rate Among Hospitalized (%)** | `(ICU Cases / Hospitalized) * 100` | `COUNT(is_icu_admitted = 1)` | `COUNT(is_hospitalized = 1)` | Selected period |
| 6 | **Recovery Rate (%)** | `(Recovered / Resolved Cases) * 100` | `COUNT(case_status = 'Recovered')` | `COUNT(case_status IN ('Recovered','Deceased'))` | Selected period |
| 7 | **Test Positivity Rate (%)** | `(Positive Tests / Tests Conducted) * 100` | `SUM(positive_tests)` | `SUM(tests_conducted)` | Daily / Monthly |
| 8 | **Avg & Median Length of Stay (Days)** | `MEAN(LOS)` / `MEDIAN(LOS)` | Sum of `length_of_stay_days` (non-null) | `COUNT(length_of_stay_days IS NOT NULL)` | Selected period |
| 9 | **Incidence per 100k Population** | `(Total Cases / Population) * 100,000` | `COUNT(case_id)` in region/facility | `SUM(distinct catchment_population)` | 24-Month / Annualized |
| 10 | **MoM Case Growth (%)** | `((Cases_t - Cases_{t-1}) / Cases_{t-1}) * 100` | `Cases_t - Cases_{t-1}` | `Cases_{t-1}` (guarded if 0) | Monthly |

---

## 8. Topic-Specific Analytical Techniques
- Time-series smoothing via **7-day rolling averages** and **Month-over-Month (MoM)** growth rates.
- **Population-normalized incidence rates** (per 100,000 catchment residents) across regions and urban/rural tiers.
- **Resolved-outcome CFR calculation** separating active/open/lost-to-followup cases from completed cases.
- **Stratified comparative risk analysis** across age cohorts, comorbidities, and vaccination tiers.
- **Dual-grain capacity analysis** linking case surges to daily test positivity and ICU occupancy (`FACT_DAILY_TESTING`).
- **Optional Baseline Risk Association Model (scikit-learn)**: Stratified Logistic Regression (`class_weight='balanced'`) evaluating associations with hospitalization, reporting Precision, Recall, F1, PR-AUC, and feature importance with strict non-clinical-decision disclaimers.

---

## 9. Public Dataset Search & Data Source Decision
### 9.1 Verified Public Datasets Evaluated
1. **Our World in Data (OWID) COVID-19 Dataset**
   - **Source**: Our World in Data (`owid/covid-19-data` legacy repository & OWID Data Catalog)
   - **Direct Download Link**: `https://covid.ourworldindata.org/data/owid-covid-data.csv` (compact catalog: `https://catalog.ourworldindata.org/garden/covid/latest/compact/compact.csv`)
   - **License**: Creative Commons Attribution 4.0 International (**CC BY 4.0**) for OWID-produced data; third-party underlying sources subject to respective terms.
   - **Record Count**: `not verified` (not downloaded in sandbox; repository frozen Aug 2024).
   - **Available Columns**: `iso_code`, `continent`, `location`, `date`, `total_cases`, `new_cases`, `new_cases_smoothed`, `total_deaths`, `new_deaths`, `reproduction_rate`, `icu_patients`, `hosp_patients`, `positive_rate`, `total_tests`, `people_vaccinated`, `people_fully_vaccinated`, `population`, `median_age`.
   - **Suitability**: High for country-level macro time-series, but lacks patient/cohort-level relational dimension tables (variant x vaccination x comorbidity x facility grain) and lacks injected quality issues.

2. **Johns Hopkins University CSSE COVID-19 Data Repository**
   - **Source**: Center for Systems Science and Engineering (CSSE) at Johns Hopkins University (`CSSEGISandData/COVID-19`)
   - **Direct Download Link**: `https://raw.githubusercontent.com/CSSEGISandData/COVID-19/master/csse_covid_19_data/csse_covid_19_time_series/time_series_covid19_confirmed_global.csv`
   - **License**: Creative Commons Attribution 4.0 International (**CC BY 4.0**) with required JHU CSSE attribution.
   - **Record Count**: `not verified` (updates concluded March 10, 2023; not downloaded in sandbox).
   - **Available Columns**: `Province/State`, `Country/Region`, `Lat`, `Long`, followed by wide-format daily date columns (`1/22/20`, etc.) for confirmed cases and deaths.
   - **Suitability**: Moderate for basic global cumulative trends; unsuitable for relational star-schema modeling because it provides only aggregate counts without testing volume, vaccination status, demographics, or clinical severity.

3. **CDC COVID-19 Case Surveillance Public Use Data**
   - **Source**: U.S. Centers for Disease Control and Prevention (`data.cdc.gov`)
   - **Direct Download Link**: `not verified` (API/CSV endpoint via `data.cdc.gov` portal; dataset updates discontinued July 1, 2024).
   - **License**: U.S. Government Public Domain (free to use/redistribute with CDC attribution; low-frequency cells suppressed for privacy).
   - **Record Count**: `not verified` (multi-million-row archive; not downloaded in sandbox).
   - **Available Columns**: `case_month`, `res_state`, `age_group`, `sex`, `race`, `ethnicity`, `case_positive_specimen_interval`, `process`, `exposure_yn`, `current_status`, `symptom_status`, `hosp_yn`, `icu_yn`, `death_yn`, `underlying_conditions_yn`.
   - **Suitability**: High conceptually for case-level surveillance, but lacks pathogen variant breakdowns, daily facility testing denominators, continuous viral load/LOS metrics, and exceeds practical repo size limits without heavy pre-filtering.

### 9.2 Data Source Decision
- **Decision**: **Generate a reproducible synthetic relational dataset** (`scripts/generate_data.py`) stored in `data/raw/` and cleaned to `data/clean/`.
- **Rationale**:
  1. Network access is restricted in the execution sandbox, preventing verified local download and inspection of multi-gigabyte public archives.
  2. The project requires **7 interconnected relational tables** across two fact grains (`FACT_DISEASE_CASES` and `FACT_DAILY_TESTING`), realistic multi-pathogen trends (COVID-19 variants + Influenza-A + RSV), and **controlled data-quality fault injection** validated via `reports/injected_issues_manifest.csv`.
  3. Synthetic generation with a fixed random seed guarantees 100% reproducibility, zero PII exposure, and exact schema alignment across Python, Oracle SQL, Power BI, and Streamlit.

---

## 10. Ethics, Privacy, and Clinical Governance Notes
1. **Zero Real Patient Data (HIPAA / GDPR Alignment)**: All patient cohorts, facility names, and case IDs are 100% synthetic. No personally identifiable information (names, SSNs, phone numbers, exact birthdates, or street addresses) exists in any table.
2. **Fairness & Protected Attributes**: Attributes such as `age_group` and `biological_sex` are included exclusively for **epidemiological disparity and fairness monitoring** (identifying vulnerable cohorts needing public health outreach), never for discriminatory triage or automated decisions about individuals.
3. **Analytics Only — Not Medical Advice**: All KPIs, severity scores, and optional baseline risk-association outputs describe statistical relationships built into synthetic surveillance data. They **must never be used for clinical diagnosis, prognosis, treatment allocation, or individual-level healthcare decisions**.
