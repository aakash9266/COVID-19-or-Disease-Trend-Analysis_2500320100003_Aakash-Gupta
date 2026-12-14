# Star Schema & Relational Database Design (`COVID-19-Disease-Trend-Analysis`)

## 1. Architecture Overview
The analytical warehouse follows a **Conformed Multi-Fact Star Schema** implemented in **Oracle SQL** (`sql/oracle_schema.sql`), featuring:
- **2 Fact Tables at Distinct Grains**:
  1. `FACT_DISEASE_CASES` (Case-level grain: **1 row per laboratory-confirmed disease episode**).
  2. `FACT_DAILY_TESTING` (Facility-day grain: **1 row per sentinel facility per day**).
- **5 Conformed Dimension Tables**:
  1. `DIM_DATE` (Role-playing calendar dimension).
  2. `DIM_REGION_FACILITY` (Geography, urbanicity, catchment population, ICU capacity, and lead epidemiologist).
  3. `DIM_PATHOGEN_VARIANT` (Disease group, lineage, transmissibility, and clinical severity weight).
  4. `DIM_PATIENT_COHORT` (Anonymized age, biological sex, comorbidity tier, risk band, and socioeconomic access tier).
  5. `DIM_VACCINATION_STATUS` (Immunization tier, dose count, booster flag, and protection factor).

> See the visual Mermaid ER diagram at [`docs/er_diagram.mmd`](file:///C:/Users/Aakash/OneDrive/Documents/HCL_PROJECT/COVID-19-Disease-Trend-Analysis/docs/er_diagram.mmd).

---

## 2. Role-Playing `DIM_DATE` Design
`FACT_DISEASE_CASES` contains three temporal milestones:
1. `onset_date_key` -> `DIM_DATE(date_key)` (symptom start)
2. `report_date_key` -> `DIM_DATE(date_key)` (primary surveillance reporting date; default active relationship in Power BI)
3. `outcome_date_key` -> `DIM_DATE(date_key)` (nullable clinical resolution date; inactive relationship in Power BI invoked via `USERELATIONSHIP` when analyzing discharges/deaths by outcome date).

`FACT_DAILY_TESTING` links via `log_date_key` -> `DIM_DATE(date_key)` so monthly/weekly test positivity aligns seamlessly with monthly/weekly case volumes.

---

## 3. Fact-to-Dimension Relationships & Cardinality
| Fact Table | Dimension Table | Join Key | Cardinality | Optionality |
| :--- | :--- | :--- | :--- | :--- |
| `FACT_DISEASE_CASES` | `DIM_DATE` (Report) | `report_date_key = date_key` | Many-to-One (`N:1`) | Mandatory |
| `FACT_DISEASE_CASES` | `DIM_DATE` (Onset) | `onset_date_key = date_key` | Many-to-One (`N:1`) | Mandatory |
| `FACT_DISEASE_CASES` | `DIM_DATE` (Outcome) | `outcome_date_key = date_key` | Many-to-One (`N:1`) | Optional (NULL for active/lost) |
| `FACT_DISEASE_CASES` | `DIM_REGION_FACILITY` | `facility_id` | Many-to-One (`N:1`) | Mandatory |
| `FACT_DISEASE_CASES` | `DIM_PATHOGEN_VARIANT` | `variant_id` | Many-to-One (`N:1`) | Mandatory |
| `FACT_DISEASE_CASES` | `DIM_PATIENT_COHORT` | `cohort_id` | Many-to-One (`N:1`) | Mandatory |
| `FACT_DISEASE_CASES` | `DIM_VACCINATION_STATUS` | `vax_status_id` | Many-to-One (`N:1`) | Mandatory |
| `FACT_DAILY_TESTING` | `DIM_DATE` | `log_date_key = date_key` | Many-to-One (`N:1`) | Mandatory |
| `FACT_DAILY_TESTING` | `DIM_REGION_FACILITY` | `facility_id` | Many-to-One (`N:1`) | Mandatory |
| `FACT_DAILY_TESTING` | `DIM_PATHOGEN_VARIANT` | `variant_id` | Many-to-One (`N:1`) | Mandatory |

---

## 4. Indexing & Integrity Strategy (Oracle SQL)
- **Primary Keys**: Enforced on all 7 tables (`PK_*`).
- **Foreign Keys**: Enforced across all dimension links (`FK_*`).
- **Domain `CHECK` Constraints**: Restrict boolean flags to `(0, 1)`, valid age groups, valid comorbidity tiers, PCR Ct range `[10, 42]`, severity `[1, 10]`, `length_of_stay_days > 0` (when non-null), and `positive_tests <= tests_conducted`.
- **B-Tree Indexes**: Created on all foreign key columns (`facility_id`, `variant_id`, `cohort_id`, `vax_status_id`, `report_date_key`, `log_date_key`) plus `case_status` and `report_date` for fast analytical slicing.

---

## 5. Instructions to Render in draw.io (diagrams.net)
1. Open [https://app.diagrams.net/](https://app.diagrams.net/).
2. Click **Arrange -> Insert -> Advanced -> Mermaid...**.
3. Copy the entire contents of `docs/er_diagram.mmd` and paste into the dialog.
4. Click **Insert** to generate editable UML/ER boxes for all 7 tables and relationships.
5. Arrange `FACT_DISEASE_CASES` and `FACT_DAILY_TESTING` centrally, position the 5 `DIM_*` tables radially around them (Star layout), apply distinct header fills (blue for Facts, teal for Dimensions), and export as `docs/star_schema_diagram.png` or `.drawio` for presentations.
