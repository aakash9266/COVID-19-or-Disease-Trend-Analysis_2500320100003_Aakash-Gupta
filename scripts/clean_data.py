"""
Data Cleaning & Validation Pipeline for COVID-19 & Respiratory Disease Trend Analysis.

Reads raw tables from data/raw/, detects and logs all data-quality issues,
applies documented remediation rules without silent deletions, preserves
legitimate NULL values, enforces referential integrity, and writes clean
tables to data/clean/ plus audit logs to reports/.
"""

import json
from pathlib import Path
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
REPORTS_DIR = PROJECT_ROOT / "reports"


def build_dim_date(start: str = "2023-12-01", end: str = "2026-01-31") -> pd.DataFrame:
    """Create canonical calendar dimension supporting role-playing date keys."""
    dates = pd.date_range(start, end, freq="D")

    def get_season(month: int) -> str:
        if month in (12, 1, 2):
            return "Winter Surge"
        if month in (3, 4, 5):
            return "Spring Transition"
        if month in (6, 7, 8):
            return "Summer Lull"
        return "Autumn Wave"

    return pd.DataFrame(
        {
            "date_key": dates.strftime("%Y%m%d").astype(int),
            "full_date": dates.strftime("%Y-%m-%d"),
            "year": dates.year,
            "quarter": [f"{d.year}-Q{(d.month - 1) // 3 + 1}" for d in dates],
            "month_num": dates.month,
            "month_name": dates.strftime("%B"),
            "week_of_year": dates.isocalendar().week.astype(int),
            "day_of_week": dates.strftime("%A"),
            "is_weekend": (dates.day_of_week >= 5).astype(int),
            "epi_season": [get_season(m) for m in dates.month],
        }
    )


def parse_mixed_dates(series: pd.Series) -> tuple[pd.Series, int]:
    """Parse ISO, slash, and DD-Mon-YYYY date formats, returning datetime & non-ISO count."""
    raw_str = series.fillna("").astype(str).str.strip()
    non_empty = raw_str != ""
    iso_mask = raw_str.str.match(r"^\d{4}-\d{2}-\d{2}$")
    non_iso_count = int((non_empty & ~iso_mask).sum())

    parsed = pd.to_datetime(raw_str.where(non_empty, np.nan), format="mixed", errors="coerce")
    return parsed, non_iso_count


def standardize_boolean_flag(series: pd.Series) -> tuple[pd.Series, int]:
    """Convert heterogeneous boolean encodings (Y/N/Yes/No/True/False/1/0) to 1/0."""
    raw = series.fillna("").astype(str).str.strip()
    non_standard = int((~raw.isin(["0", "1"])).sum())
    lower = raw.str.lower()
    mapping = {"1": 1, "y": 1, "yes": 1, "true": 1, "0": 0, "n": 0, "no": 0, "false": 0}
    cleaned = lower.map(mapping).fillna(0).astype(int)
    return cleaned, non_standard


def clean_cases(
    raw_cases: pd.DataFrame,
    valid_facs: set[str],
    valid_vars: set[str],
    valid_cohs: set[str],
    valid_vaxs: set[str],
    log_rows: list[dict],
) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Clean raw_cases.csv and return (clean_df, quarantined_df, stats)."""
    df = raw_cases.copy()
    original_count = len(df)

    # 1. Deduplication rule: strip case_id whitespace, sort preferring ISO dates & resolved records, keep first
    df["case_id"] = df["case_id"].astype(str).str.strip()
    df["_is_iso"] = df["report_date"].astype(str).str.match(r"^\d{4}-\d{2}-\d{2}$").astype(int)
    df["_has_outcome"] = df["outcome_date"].fillna("").astype(str).str.strip().ne("").astype(int)
    df = df.sort_values(["case_id", "_is_iso", "_has_outcome"], ascending=[True, False, False])
    dup_mask = df.duplicated(subset=["case_id"], keep="first")
    dup_count = int(dup_mask.sum())
    df = df.loc[~dup_mask].drop(columns=["_is_iso", "_has_outcome"]).reset_index(drop=True)
    log_rows.append(
        {
            "issue": "duplicate_case_records",
            "rule_applied": "Trimmed case_id whitespace; retained first record prioritizing ISO report_date and non-null outcome_date",
            "source_file": "raw_cases.csv",
            "rows_affected": dup_count,
        }
    )

    # 2. Foreign key referential integrity check (quarantine orphans, never silently drop)
    fk_valid = (
        df["facility_id"].isin(valid_facs)
        & df["variant_id"].isin(valid_vars)
        & df["cohort_id"].isin(valid_cohs)
        & df["vax_status_id"].isin(valid_vaxs)
    )
    quarantined_df = df.loc[~fk_valid].copy()
    quarantined_df["quarantine_reason"] = "Orphan foreign key (facility_id, variant_id, cohort_id, or vax_status_id not in dimension table)"
    orphan_count = len(quarantined_df)
    df = df.loc[fk_valid].reset_index(drop=True)
    log_rows.append(
        {
            "issue": "orphan_foreign_keys_cases",
            "rule_applied": "Moved records failing dimension FK lookup to data/clean/quarantined_cases.csv",
            "source_file": "raw_cases.csv",
            "rows_affected": orphan_count,
        }
    )

    # 3. Standardize transmission_channel (missing, inconsistent casing/typos, invalid codes)
    ch_raw = df["transmission_channel"].fillna("").astype(str)
    missing_ch = int((ch_raw.str.strip() == "").sum())
    ch_norm = ch_raw.str.strip().str.lower()

    canonical_ch = {
        "household": "Household",
        "workplace/school": "Workplace/School",
        "community/transit": "Community/Transit",
        "comunity/transit": "Community/Transit",
        "healthcare-associated": "Healthcare-Associated",
        "healthcare associated": "Healthcare-Associated",
        "travel-imported": "Travel-Imported",
        "travel imported": "Travel-Imported",
    }
    valid_exact = {"Household", "Workplace/School", "Community/Transit", "Healthcare-Associated", "Travel-Imported"}
    inconsistent_ch = int((~ch_raw.isin(valid_exact) & ch_norm.isin(canonical_ch.keys())).sum())
    invalid_ch = int(((ch_raw.str.strip() != "") & (~ch_norm.isin(canonical_ch.keys()))).sum())

    df["transmission_channel"] = ch_norm.map(canonical_ch).fillna("Unknown")
    log_rows.append(
        {
            "issue": "missing_transmission_channel",
            "rule_applied": "Mapped blank transmission_channel to 'Unknown' without dropping case",
            "source_file": "raw_cases.csv",
            "rows_affected": missing_ch,
        }
    )
    log_rows.append(
        {
            "issue": "inconsistent_channel_labels",
            "rule_applied": "Trimmed whitespace and normalized casing/spelling to 5 canonical channels",
            "source_file": "raw_cases.csv",
            "rows_affected": inconsistent_ch,
        }
    )
    log_rows.append(
        {
            "issue": "invalid_transmission_channel",
            "rule_applied": "Mapped unrecognized codes (e.g. UNKNOWN_CODE, ERR_99) to 'Unknown'",
            "source_file": "raw_cases.csv",
            "rows_affected": invalid_ch,
        }
    )

    # 4. Standardize case_status
    st_raw = df["case_status"].fillna("").astype(str)
    valid_statuses = {
        "Recovered",
        "Deceased",
        "Hospitalized_Active",
        "Home_Isolation_Active",
        "Lost_to_Followup",
    }
    st_norm = st_raw.str.strip().str.lower().str.replace("-", "_", regex=False).str.replace(" ", "_", regex=False)
    status_map = {
        "recovered": "Recovered",
        "deceased": "Deceased",
        "hospitalized_active": "Hospitalized_Active",
        "home_isolation_active": "Home_Isolation_Active",
        "lost_to_followup": "Lost_to_Followup",
        "lost_to_follow_up": "Lost_to_Followup",
    }
    inconsistent_st = int((~st_raw.isin(valid_statuses) & st_norm.isin(status_map.keys())).sum())
    df["case_status"] = st_norm.map(status_map).fillna("Lost_to_Followup")
    log_rows.append(
        {
            "issue": "inconsistent_status_labels",
            "rule_applied": "Normalized case, spaces, and hyphens to 5 canonical case_status values",
            "source_file": "raw_cases.csv",
            "rows_affected": inconsistent_st,
        }
    )

    # 5. Standardize boolean flags (counted across all 3 columns)
    flag_changes = 0
    for col in ["is_hospitalized", "is_icu_admitted", "is_deceased"]:
        cleaned_flag, cnt = standardize_boolean_flag(df[col])
        df[col] = cleaned_flag
        flag_changes += cnt
    # Consistency check: ICU requires hospitalization; deceased matches status
    df.loc[df["is_hospitalized"] == 0, "is_icu_admitted"] = 0
    df["is_deceased"] = (df["case_status"] == "Deceased").astype(int)
    log_rows.append(
        {
            "issue": "inconsistent_boolean_flag_encoding",
            "rule_applied": "Standardized Y/N/Yes/No/True/False/1/0 across flag columns into integer 0/1",
            "source_file": "raw_cases.csv",
            "rows_affected": flag_changes,
        }
    )

    # 6. Date parsing & validation
    rep_dt, non_iso_rep = parse_mixed_dates(df["report_date"])
    ons_dt, non_iso_ons = parse_mixed_dates(df["onset_date"])
    out_dt, _ = parse_mixed_dates(df["outcome_date"])
    log_rows.append(
        {
            "issue": "non_standard_report_date_format",
            "rule_applied": "Parsed YYYY/MM/DD and DD-Mon-YYYY strings to standardized ISO YYYY-MM-DD",
            "source_file": "raw_cases.csv",
            "rows_affected": non_iso_rep + non_iso_ons,
        }
    )

    # Detect reversed outcome_date (< report_date or < onset_date)
    rev_mask = out_dt.notna() & ((out_dt < rep_dt) | (out_dt < ons_dt))
    rev_count = int(rev_mask.sum())
    out_dt = out_dt.where(~rev_mask, pd.NaT)
    df.loc[rev_mask, "recovery_days"] = np.nan
    log_rows.append(
        {
            "issue": "outcome_date_earlier_than_report_date",
            "rule_applied": "Nullified corrupted outcome_date and recovery_days where outcome_date < report_date (retained case record)",
            "source_file": "raw_cases.csv",
            "rows_affected": rev_count,
        }
    )

    # 7. Numeric range validation & missing value preservation (never coerce NULL to 0)
    df["viral_load_ct"] = pd.to_numeric(df["viral_load_ct"], errors="coerce")
    miss_ct = int(df["viral_load_ct"].isna().sum())
    inv_ct_mask = df["viral_load_ct"].notna() & ((df["viral_load_ct"] < 10.0) | (df["viral_load_ct"] > 42.0))
    inv_ct_count = int(inv_ct_mask.sum())
    df.loc[inv_ct_mask, "viral_load_ct"] = np.nan
    log_rows.append(
        {
            "issue": "missing_viral_load_ct",
            "rule_applied": "Preserved missing viral_load_ct as NULL (excluded from Ct averages, never zero-filled)",
            "source_file": "raw_cases.csv",
            "rows_affected": miss_ct,
        }
    )
    log_rows.append(
        {
            "issue": "impossible_viral_load_ct",
            "rule_applied": "Nullified viral_load_ct values outside valid PCR range [10.0, 42.0]",
            "source_file": "raw_cases.csv",
            "rows_affected": inv_ct_count,
        }
    )

    df["symptom_severity_score"] = pd.to_numeric(df["symptom_severity_score"], errors="coerce")
    miss_sev = int(df["symptom_severity_score"].isna().sum())
    inv_sev_mask = df["symptom_severity_score"].notna() & ((df["symptom_severity_score"] < 1.0) | (df["symptom_severity_score"] > 10.0))
    inv_sev_count = int(inv_sev_mask.sum())
    df.loc[inv_sev_mask, "symptom_severity_score"] = np.nan
    log_rows.append(
        {
            "issue": "missing_symptom_severity_score",
            "rule_applied": "Preserved missing symptom_severity_score as NULL",
            "source_file": "raw_cases.csv",
            "rows_affected": miss_sev,
        }
    )
    log_rows.append(
        {
            "issue": "impossible_symptom_severity",
            "rule_applied": "Nullified symptom_severity_score values outside valid scale [1.0, 10.0]",
            "source_file": "raw_cases.csv",
            "rows_affected": inv_sev_count,
        }
    )

    df["treatment_cost_usd"] = pd.to_numeric(df["treatment_cost_usd"], errors="coerce")
    inv_cost_mask = df["treatment_cost_usd"].notna() & ((df["treatment_cost_usd"] < 0.0) | (df["treatment_cost_usd"] > 250000.0))
    inv_cost_count = int(inv_cost_mask.sum())
    df.loc[inv_cost_mask, "treatment_cost_usd"] = np.nan
    log_rows.append(
        {
            "issue": "impossible_treatment_cost",
            "rule_applied": "Nullified negative or extreme outlier (> $250,000) treatment_cost_usd values",
            "source_file": "raw_cases.csv",
            "rows_affected": inv_cost_count,
        }
    )

    df["length_of_stay_days"] = pd.to_numeric(df["length_of_stay_days"], errors="coerce")
    neg_los_mask = df["length_of_stay_days"].notna() & (df["length_of_stay_days"] <= 0.0)
    neg_los_count = int(neg_los_mask.sum())
    df.loc[neg_los_mask, "length_of_stay_days"] = np.nan
    log_rows.append(
        {
            "issue": "negative_length_of_stay_days",
            "rule_applied": "Nullified negative/zero length_of_stay_days (never coerced to 0)",
            "source_file": "raw_cases.csv",
            "rows_affected": neg_los_count,
        }
    )

    # Legitimate NULL preservation audit (informational verification)
    legit_null_los = int(((df["is_hospitalized"] == 0) & df["length_of_stay_days"].isna()).sum())
    legit_null_out = int((df["case_status"].isin(["Hospitalized_Active", "Home_Isolation_Active", "Lost_to_Followup"]) & out_dt.isna()).sum())
    log_rows.append(
        {
            "issue": "legitimate_empty_los_non_hospitalized",
            "rule_applied": "Verified & retained NULL length_of_stay_days for non-hospitalized cases (not treated as error)",
            "source_file": "raw_cases.csv",
            "rows_affected": legit_null_los,
        }
    )
    log_rows.append(
        {
            "issue": "legitimate_empty_outcome_unresolved",
            "rule_applied": "Verified & retained NULL outcome_date & recovery_days for active/lost cases (excluded from CFR denominator)",
            "source_file": "raw_cases.csv",
            "rows_affected": legit_null_out,
        }
    )

    # Recompute/assign canonical ISO date strings & integer date keys for Star Schema
    df["report_date"] = rep_dt.dt.strftime("%Y-%m-%d")
    df["onset_date"] = ons_dt.dt.strftime("%Y-%m-%d")
    df["outcome_date"] = out_dt.dt.strftime("%Y-%m-%d")
    df["report_date_key"] = rep_dt.dt.strftime("%Y%m%d").astype(int)
    df["onset_date_key"] = ons_dt.dt.strftime("%Y%m%d").astype(int)
    df["outcome_date_key"] = out_dt.dt.strftime("%Y%m%d")
    df["outcome_date_key"] = pd.to_numeric(df["outcome_date_key"], errors="coerce").astype("Int64")

    ordered_cols = [
        "case_id",
        "report_date_key",
        "onset_date_key",
        "outcome_date_key",
        "report_date",
        "onset_date",
        "outcome_date",
        "facility_id",
        "variant_id",
        "cohort_id",
        "vax_status_id",
        "transmission_channel",
        "case_status",
        "symptom_severity_score",
        "viral_load_ct",
        "is_hospitalized",
        "is_icu_admitted",
        "is_deceased",
        "length_of_stay_days",
        "recovery_days",
        "treatment_cost_usd",
    ]
    df = df[ordered_cols].sort_values(["report_date", "case_id"]).reset_index(drop=True)

    stats = {
        "original_rows": original_count,
        "cleaned_rows": len(df),
        "duplicates_removed": dup_count,
        "quarantined_orphan_rows": orphan_count,
        "missing_values_observed_non_key": miss_ct + miss_sev + missing_ch,
        "invalid_or_inconsistent_values_remediated": (
            inconsistent_ch
            + invalid_ch
            + inconsistent_st
            + flag_changes
            + non_iso_rep
            + non_iso_ons
            + rev_count
            + inv_ct_count
            + inv_sev_count
            + inv_cost_count
            + neg_los_count
        ),
        "legitimate_nulls_retained_los": legit_null_los,
        "legitimate_nulls_retained_unresolved": legit_null_out,
    }
    return df, quarantined_df, stats


def clean_daily_testing(
    raw_testing: pd.DataFrame,
    valid_facs: set[str],
    valid_vars: set[str],
    log_rows: list[dict],
) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Clean raw_daily_testing.csv and return (clean_df, quarantined_df, stats)."""
    df = raw_testing.copy()
    original_count = len(df)

    df["testing_log_id"] = df["testing_log_id"].astype(str).str.strip()
    dup_mask = df.duplicated(subset=["testing_log_id"], keep="first")
    dup_count = int(dup_mask.sum())
    df = df.loc[~dup_mask].reset_index(drop=True)
    log_rows.append(
        {
            "issue": "duplicate_testing_logs",
            "rule_applied": "Removed duplicate testing_log_id records keeping first entry",
            "source_file": "raw_daily_testing.csv",
            "rows_affected": dup_count,
        }
    )

    fk_valid = df["facility_id"].isin(valid_facs) & df["variant_id"].isin(valid_vars)
    quarantined_df = df.loc[~fk_valid].copy()
    quarantined_df["quarantine_reason"] = "Orphan facility_id or variant_id in daily testing log"
    orphan_count = len(quarantined_df)
    df = df.loc[fk_valid].reset_index(drop=True)
    log_rows.append(
        {
            "issue": "orphan_foreign_keys_testing",
            "rule_applied": "Moved orphan daily testing logs to data/clean/quarantined_testing.csv",
            "source_file": "raw_daily_testing.csv",
            "rows_affected": orphan_count,
        }
    )

    df["tests_conducted"] = pd.to_numeric(df["tests_conducted"], errors="coerce")
    df["positive_tests"] = pd.to_numeric(df["positive_tests"], errors="coerce")

    neg_tests_mask = df["tests_conducted"].notna() & (df["tests_conducted"] < 0)
    neg_tests_cnt = int(neg_tests_mask.sum())
    df.loc[neg_tests_mask, ["tests_conducted", "positive_tests"]] = np.nan
    log_rows.append(
        {
            "issue": "negative_tests_conducted",
            "rule_applied": "Nullified tests_conducted and positive_tests where tests_conducted < 0 (preserved ICU capacity row)",
            "source_file": "raw_daily_testing.csv",
            "rows_affected": neg_tests_cnt,
        }
    )

    pos_gt_mask = df["tests_conducted"].notna() & df["positive_tests"].notna() & (df["positive_tests"] > df["tests_conducted"])
    pos_gt_cnt = int(pos_gt_mask.sum())
    df.loc[pos_gt_mask, ["tests_conducted", "positive_tests"]] = np.nan
    log_rows.append(
        {
            "issue": "positive_tests_exceeds_conducted",
            "rule_applied": "Nullified corrupted test counts where positive_tests > tests_conducted",
            "source_file": "raw_daily_testing.csv",
            "rows_affected": pos_gt_cnt,
        }
    )

    df["tests_conducted"] = df["tests_conducted"].astype("Int64")
    df["positive_tests"] = df["positive_tests"].astype("Int64")

    log_dt, _ = parse_mixed_dates(df["log_date"])
    df["log_date"] = log_dt.dt.strftime("%Y-%m-%d")
    df["log_date_key"] = log_dt.dt.strftime("%Y%m%d").astype(int)

    ordered_cols = [
        "testing_log_id",
        "log_date_key",
        "log_date",
        "facility_id",
        "variant_id",
        "tests_conducted",
        "positive_tests",
        "icu_beds_occupied",
        "staff_on_duty",
    ]
    df = df[ordered_cols].sort_values(["log_date", "facility_id"]).reset_index(drop=True)

    stats = {
        "original_rows": original_count,
        "cleaned_rows": len(df),
        "duplicates_removed": dup_count,
        "quarantined_orphan_rows": orphan_count,
        "invalid_test_count_rows_nullified": neg_tests_cnt + pos_gt_cnt,
    }
    return df, quarantined_df, stats


def main() -> None:
    """Execute full cleaning workflow and export cleaned CSVs & audit logs."""
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    dim_fac = pd.read_csv(RAW_DIR / "raw_dim_region_facility.csv", keep_default_na=False)
    dim_var = pd.read_csv(RAW_DIR / "raw_dim_pathogen_variant.csv", keep_default_na=False)
    dim_coh = pd.read_csv(RAW_DIR / "raw_dim_patient_cohort.csv", keep_default_na=False)
    dim_vax = pd.read_csv(RAW_DIR / "raw_dim_vaccination_status.csv", keep_default_na=False)
    dim_date = build_dim_date()

    raw_cases = pd.read_csv(RAW_DIR / "raw_cases.csv", dtype=str)
    raw_testing = pd.read_csv(RAW_DIR / "raw_daily_testing.csv", dtype=str)

    log_rows: list[dict] = []
    clean_cases_df, q_cases_df, case_stats = clean_cases(
        raw_cases,
        set(dim_fac["facility_id"]),
        set(dim_var["variant_id"]),
        set(dim_coh["cohort_id"]),
        set(dim_vax["vax_status_id"]),
        log_rows,
    )
    clean_testing_df, q_testing_df, test_stats = clean_daily_testing(
        raw_testing,
        set(dim_fac["facility_id"]),
        set(dim_var["variant_id"]),
        log_rows,
    )

    # Save cleaned dimensions and facts
    dim_date.to_csv(CLEAN_DIR / "dim_date.csv", index=False)
    dim_fac.to_csv(CLEAN_DIR / "dim_region_facility.csv", index=False)
    dim_var.to_csv(CLEAN_DIR / "dim_pathogen_variant.csv", index=False)
    dim_coh.to_csv(CLEAN_DIR / "dim_patient_cohort.csv", index=False)
    dim_vax.to_csv(CLEAN_DIR / "dim_vaccination_status.csv", index=False)
    clean_cases_df.to_csv(CLEAN_DIR / "fact_disease_cases.csv", index=False)
    clean_testing_df.to_csv(CLEAN_DIR / "fact_daily_testing.csv", index=False)
    q_cases_df.to_csv(CLEAN_DIR / "quarantined_cases.csv", index=False)
    q_testing_df.to_csv(CLEAN_DIR / "quarantined_testing.csv", index=False)

    log_df = pd.DataFrame(log_rows)
    log_df.to_csv(REPORTS_DIR / "data_quality_log.csv", index=False)

    summary = {
        "fact_disease_cases": case_stats,
        "fact_daily_testing": test_stats,
    }
    with open(REPORTS_DIR / "data_quality_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("Data cleaning completed successfully.")
    print(f"  fact_disease_cases.csv: {case_stats['original_rows']} raw -> {case_stats['cleaned_rows']} clean "
          f"(removed {case_stats['duplicates_removed']} dups, quarantined {case_stats['quarantined_orphan_rows']} orphans)")
    print(f"  fact_daily_testing.csv: {test_stats['original_rows']} raw -> {test_stats['cleaned_rows']} clean "
          f"(removed {test_stats['duplicates_removed']} dups, quarantined {test_stats['quarantined_orphan_rows']} orphans)")


if __name__ == "__main__":
    main()
