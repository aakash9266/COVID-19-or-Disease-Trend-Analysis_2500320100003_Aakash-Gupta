"""
Synthetic Data Generator for COVID-19 & Respiratory Disease Trend Analysis.

Generates 6 raw relational CSV tables in data/raw/ spanning 24 months (2024-2025)
with realistic epidemiological seasonality, outcome drivers, controlled noise,
and injected data-quality anomalies logged to reports/injected_issues_manifest.csv.
"""

from pathlib import Path
import random
import numpy as np
import pandas as pd

# ==============================================================================
# CONFIGURATION (Reproducible Seed, Date Range, Row Counts)
# ==============================================================================
RANDOM_SEED = 42
START_DATE = "2024-01-01"
END_DATE = "2025-12-31"
N_BASE_CASES = 15000

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
REPORTS_DIR = PROJECT_ROOT / "reports"


def sigmoid(x: np.ndarray) -> np.ndarray:
    """Numerically stable logistic sigmoid function."""
    x_clipped = np.clip(x, -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-x_clipped))


def build_dim_region_facility() -> pd.DataFrame:
    """Create 24 sentinel healthcare facilities across 6 regions and 4 urban/rural tiers."""
    regions = [
        ("North", "Northern Province", ["Dr. Elena Rostova", "Dr. Marcus Vance"]),
        ("South", "Southern Province", ["Dr. Priya Nair", "Dr. Carlos Mendez"]),
        ("East", "Eastern Province", ["Dr. Wei Chen", "Dr. Hannah Kim"]),
        ("West", "Western Province", ["Dr. Samuel Okafor", "Dr. Claire Bennett"]),
        ("Central", "Central Plateau", ["Dr. Arjun Mehta", "Dr. Sofia Rossi"]),
        ("Coastal", "Coastal Belt", ["Dr. Liam Brooks", "Dr. Fatima Al-Zahra"]),
    ]
    tiers = [
        ("Metro", "Tertiary Hospital", 420000, 68),
        ("Urban", "Regional Medical Center", 260000, 42),
        ("Semi-Urban", "Community General Hospital", 145000, 22),
        ("Rural", "Sentinel District Clinic", 75000, 10),
    ]
    rows = []
    fac_idx = 1
    for reg_name, state_prov, epis in regions:
        for t_idx, (tier, fac_type, base_pop, base_icu) in enumerate(tiers):
            fac_id = f"FAC-{fac_idx:03d}"
            pop_adj = int(base_pop * (0.9 + 0.05 * ((fac_idx + t_idx) % 5)))
            icu_adj = int(base_icu + ((fac_idx % 3) * 4))
            rows.append(
                {
                    "facility_id": fac_id,
                    "facility_name": f"{reg_name} {tier} {fac_type}",
                    "facility_type": fac_type,
                    "region_name": reg_name,
                    "state_province": state_prov,
                    "urban_rural_tier": tier,
                    "catchment_population": pop_adj,
                    "icu_bed_capacity": icu_adj,
                    "lead_epidemiologist": epis[t_idx % 2],
                }
            )
            fac_idx += 1
    return pd.DataFrame(rows)


def build_dim_pathogen_variant() -> pd.DataFrame:
    """Create 6 respiratory pathogen/variant records across COVID-19, Influenza-A, and RSV."""
    data = [
        ("VAR-01", "COVID-19", "Omicron JN.1", "JN.1", 1.18, 1.05, "2024-Q1"),
        ("VAR-02", "COVID-19", "Omicron KP.2", "KP.2", 1.28, 0.92, "2024-Q2"),
        ("VAR-03", "COVID-19", "Omicron XEC", "XEC", 1.36, 1.00, "2024-Q4"),
        ("VAR-04", "Influenza-A", "Influenza H1N1", "A/H1N1", 1.10, 1.12, "2024-Q1"),
        ("VAR-05", "Influenza-A", "Influenza H3N2", "A/H3N2", 1.16, 1.18, "2024-Q4"),
        ("VAR-06", "RSV", "RSV-A/B", "RSV-AB", 1.04, 1.24, "2024-Q1"),
    ]
    cols = [
        "variant_id",
        "disease_name",
        "variant_name",
        "variant_lineage",
        "transmissibility_index",
        "severity_weight",
        "emergence_quarter",
    ]
    return pd.DataFrame(data, columns=cols)


def build_dim_patient_cohort() -> pd.DataFrame:
    """Create 45 anonymized demographic & comorbidity risk cohorts (zero PII)."""
    age_groups = ["0-17", "18-34", "35-49", "50-64", "65+"]
    sexes = ["Female", "Male", "Other/Not Specified"]
    comorbidities = ["None", "Moderate (1-2)", "High (3+)"]
    socio_tiers = [
        "Tier 1 - High Access",
        "Tier 2 - Moderate Access",
        "Tier 3 - Underserved",
    ]
    rows = []
    cid = 1
    for age in age_groups:
        for sex in sexes:
            for comorb in comorbidities:
                risk_pts = (
                    (0 if age in ("0-17", "18-34") else (1 if age == "35-49" else (2 if age == "50-64" else 3)))
                    + (0 if comorb == "None" else (1 if comorb == "Moderate (1-2)" else 2))
                )
                if risk_pts <= 1:
                    band = "Low"
                elif risk_pts == 2:
                    band = "Medium"
                elif risk_pts == 3:
                    band = "High"
                else:
                    band = "Critical"
                rows.append(
                    {
                        "cohort_id": f"COH-{cid:03d}",
                        "age_group": age,
                        "biological_sex": sex,
                        "comorbidity_tier": comorb,
                        "risk_score_band": band,
                        "socioeconomic_index": socio_tiers[(cid - 1) % len(socio_tiers)],
                    }
                )
                cid += 1
    return pd.DataFrame(rows)


def build_dim_vaccination_status() -> pd.DataFrame:
    """Create 4 vaccination protection tiers."""
    data = [
        ("VAX-01", "Unvaccinated", 0, "N", 0.00),
        ("VAX-02", "Partial", 1, "N", 0.35),
        ("VAX-03", "Fully Vaccinated", 2, "N", 0.62),
        ("VAX-04", "Boosted", 3, "Y", 0.78),
    ]
    return pd.DataFrame(
        data,
        columns=[
            "vax_status_id",
            "vaccination_tier",
            "doses_received",
            "booster_flag",
            "protection_factor",
        ],
    )


def compute_daily_wave_weights(dates: pd.DatetimeIndex) -> np.ndarray:
    """Generate seasonal respiratory wave intensity over the 24-month window."""
    day_idx = np.arange(len(dates), dtype=float)
    # Winter surges (Jan-Feb 2024, Jan 2025, Dec 2025) + minor summer waves (Aug 2024, Aug 2025)
    intensity = (
        0.55
        + 1.60 * np.exp(-0.5 * ((day_idx - 35) / 28.0) ** 2)
        + 0.70 * np.exp(-0.5 * ((day_idx - 215) / 25.0) ** 2)
        + 1.85 * np.exp(-0.5 * ((day_idx - 375) / 30.0) ** 2)
        + 0.75 * np.exp(-0.5 * ((day_idx - 580) / 26.0) ** 2)
        + 1.45 * np.exp(-0.5 * ((day_idx - 705) / 24.0) ** 2)
    )
    # Weekend reporting dip
    is_weekend = dates.day_of_week >= 5
    intensity = np.where(is_weekend, intensity * 0.72, intensity)
    return intensity / intensity.sum()


def sample_variant_for_date(date_val: pd.Timestamp, rng: np.random.Generator) -> str:
    """Sample pathogen variant based on temporal replacement & winter co-circulation."""
    month = date_val.month
    year = date_val.year
    is_winter = month in (11, 12, 1, 2, 3)

    if year == 2024 and month <= 4:
        probs = [0.46, 0.08, 0.00, 0.20, 0.12, 0.14] if is_winter else [0.58, 0.16, 0.00, 0.10, 0.08, 0.08]
    elif year == 2024 and month <= 9:
        probs = [0.16, 0.56, 0.08, 0.06, 0.06, 0.08]
    elif year == 2024:
        probs = [0.05, 0.25, 0.30, 0.15, 0.14, 0.11]
    elif year == 2025 and month <= 4:
        probs = [0.02, 0.18, 0.36, 0.17, 0.16, 0.11] if is_winter else [0.02, 0.25, 0.48, 0.09, 0.09, 0.07]
    elif year == 2025 and month <= 9:
        probs = [0.01, 0.20, 0.58, 0.07, 0.07, 0.07]
    else:
        probs = [0.01, 0.14, 0.42, 0.15, 0.16, 0.12]

    variants = ["VAR-01", "VAR-02", "VAR-03", "VAR-04", "VAR-05", "VAR-06"]
    return str(rng.choice(variants, p=probs))


def generate_base_cases(
    rng: np.random.Generator,
    dim_fac: pd.DataFrame,
    dim_var: pd.DataFrame,
    dim_coh: pd.DataFrame,
    dim_vax: pd.DataFrame,
) -> pd.DataFrame:
    """Generate 15,000 realistic disease case records with causal drivers and noise."""
    dates = pd.date_range(START_DATE, END_DATE, freq="D")
    date_probs = compute_daily_wave_weights(dates)
    sampled_report_dates = pd.to_datetime(rng.choice(dates, size=N_BASE_CASES, p=date_probs))

    # Regional outbreak asymmetry: North & Coastal slightly higher volume
    fac_weights = np.array(
        [
            1.35 if r in ("North", "Coastal") else (1.05 if r in ("East", "West") else 0.85)
            for r in dim_fac["region_name"]
        ]
    )
    fac_weights = fac_weights * np.array(
        [
            1.45 if t == "Metro" else (1.15 if t == "Urban" else (0.85 if t == "Semi-Urban" else 0.65))
            for t in dim_fac["urban_rural_tier"]
        ]
    )
    fac_weights /= fac_weights.sum()
    sampled_fac_ids = rng.choice(dim_fac["facility_id"], size=N_BASE_CASES, p=fac_weights)

    # Cohorts: skip excessive 'Other/Not Specified' share (~4%), realistic age/comorbidity spread
    coh_weights = []
    for _, row in dim_coh.iterrows():
        w = 0.08 if row["biological_sex"] == "Other/Not Specified" else 1.0
        if row["age_group"] in ("35-49", "50-64"):
            w *= 1.25
        elif row["age_group"] == "65+":
            w *= 1.10
        if row["comorbidity_tier"] == "None":
            w *= 1.35
        elif row["comorbidity_tier"] == "High (3+)":
            w *= 0.65
        coh_weights.append(w)
    coh_weights = np.array(coh_weights) / sum(coh_weights)
    sampled_coh_ids = rng.choice(dim_coh["cohort_id"], size=N_BASE_CASES, p=coh_weights)

    # Vaccination status: slightly higher boosted share in 2025 and older groups
    vax_ids_list = dim_vax["vax_status_id"].tolist()
    sampled_variants = np.array([sample_variant_for_date(d, rng) for d in sampled_report_dates])

    # Lookup maps
    fac_map = dim_fac.set_index("facility_id").to_dict("index")
    var_map = dim_var.set_index("variant_id").to_dict("index")
    coh_map = dim_coh.set_index("cohort_id").to_dict("index")
    vax_map = dim_vax.set_index("vax_status_id").to_dict("index")

    sampled_vax_ids = []
    for coh_id, dt in zip(sampled_coh_ids, sampled_report_dates):
        age = coh_map[coh_id]["age_group"]
        if age == "65+":
            p = [0.16, 0.14, 0.34, 0.36]
        elif age == "0-17":
            p = [0.34, 0.24, 0.32, 0.10]
        else:
            p = [0.22, 0.18, 0.38, 0.22]
        if dt.year == 2025:
            p = [max(0.08, p[0] - 0.04), p[1], p[2], p[3] + 0.04]
            p = np.array(p) / sum(p)
        sampled_vax_ids.append(rng.choice(vax_ids_list, p=p))
    sampled_vax_ids = np.array(sampled_vax_ids)

    channels = ["Household", "Workplace/School", "Community/Transit", "Healthcare-Associated", "Travel-Imported"]
    sampled_channels = []
    for coh_id in sampled_coh_ids:
        age = coh_map[coh_id]["age_group"]
        if age == "65+":
            p = [0.34, 0.06, 0.32, 0.22, 0.06]
        elif age == "0-17":
            p = [0.32, 0.44, 0.18, 0.02, 0.04]
        else:
            p = [0.28, 0.28, 0.28, 0.06, 0.10]
        sampled_channels.append(rng.choice(channels, p=p))
    sampled_channels = np.array(sampled_channels)

    # Numeric drivers + outcomes
    age_risk = np.array(
        [
            {"0-17": -0.4, "18-34": -0.5, "35-49": 0.0, "50-64": 0.75, "65+": 1.65}[coh_map[c]["age_group"]]
            for c in sampled_coh_ids
        ]
    )
    comorb_risk = np.array(
        [
            {"None": -0.35, "Moderate (1-2)": 0.55, "High (3+)": 1.35}[coh_map[c]["comorbidity_tier"]]
            for c in sampled_coh_ids
        ]
    )
    vax_prot = np.array([vax_map[v]["protection_factor"] for v in sampled_vax_ids])
    var_sev = np.array([var_map[v]["severity_weight"] for v in sampled_variants])
    var_trans = np.array([var_map[v]["transmissibility_index"] for v in sampled_variants])
    tier_risk = np.array(
        [
            {"Metro": 0.0, "Urban": 0.05, "Semi-Urban": 0.12, "Rural": 0.22}[fac_map[f]["urban_rural_tier"]]
            for f in sampled_fac_ids
        ]
    )
    channel_risk = np.where(sampled_channels == "Healthcare-Associated", 0.65, 0.0)

    # Viral load Ct (lower Ct = higher viral load)
    ct_raw = (
        25.5
        - 2.2 * (var_trans - 1.0)
        + 2.4 * vax_prot
        - 0.6 * comorb_risk
        + rng.normal(0.0, 3.2, N_BASE_CASES)
    )
    viral_load_ct = np.round(np.clip(ct_raw, 12.0, 38.0), 1)

    # Symptom severity score (1 to 10)
    sev_raw = (
        4.3
        + 0.75 * age_risk
        + 0.85 * comorb_risk
        + 1.15 * (var_sev - 1.0)
        - 1.65 * vax_prot
        + 0.14 * (25.0 - viral_load_ct)
        + 0.40 * channel_risk
        + rng.normal(0.0, 1.1, N_BASE_CASES)
    )
    symptom_severity_score = np.round(np.clip(sev_raw, 1.0, 10.0), 1)

    # Hospitalization probability (target ~14-16% overall)
    hosp_logit = (
        -2.10
        + 0.90 * age_risk
        + 0.85 * comorb_risk
        + 0.42 * (symptom_severity_score - 5.0)
        + 0.06 * (24.0 - viral_load_ct)
        + 0.95 * (var_sev - 1.0)
        - 1.45 * vax_prot
        + tier_risk
        + channel_risk
        + rng.normal(0.0, 0.35, N_BASE_CASES)
    )
    hosp_prob = sigmoid(hosp_logit)
    is_hospitalized = (rng.random(N_BASE_CASES) < hosp_prob).astype(int)

    # ICU probability among hospitalized (target ~24% of hospitalized => ~3.6% overall)
    icu_logit = (
        -1.65
        + 0.55 * age_risk
        + 0.55 * comorb_risk
        + 0.35 * (symptom_severity_score - 6.5)
        - 0.70 * vax_prot
        + 0.50 * (var_sev - 1.0)
    )
    icu_prob = sigmoid(icu_logit)
    is_icu_admitted = np.where(is_hospitalized == 1, (rng.random(N_BASE_CASES) < icu_prob).astype(int), 0)

    # Onset date: 1 to 6 days before report date (slightly longer in Rural)
    onset_lag = rng.integers(1, 5, size=N_BASE_CASES) + np.where(tier_risk > 0.15, rng.integers(0, 3, N_BASE_CASES), 0)
    onset_dates = sampled_report_dates - pd.to_timedelta(onset_lag, unit="D")

    # Case resolution status: ~4.5% active / lost_to_followup (higher near end of Dec 2025)
    end_dt = pd.Timestamp(END_DATE)
    days_to_end = (end_dt - sampled_report_dates).days
    active_prob = np.where(days_to_end <= 14, 0.22, np.where(days_to_end <= 30, 0.09, 0.032))
    is_unresolved = rng.random(N_BASE_CASES) < active_prob

    # Mortality probability among resolved cases (target ~1.8% - 2.3% resolved CFR)
    death_logit = (
        -5.15
        + 1.25 * is_hospitalized
        + 1.55 * is_icu_admitted
        + 0.85 * age_risk
        + 0.55 * comorb_risk
        - 1.15 * vax_prot
        + 0.65 * tier_risk
        + 0.20 * (symptom_severity_score - 6.0)
    )
    death_prob = sigmoid(death_logit)

    case_statuses = []
    is_deceased = np.zeros(N_BASE_CASES, dtype=int)
    length_of_stay = np.full(N_BASE_CASES, np.nan)
    recovery_days = np.full(N_BASE_CASES, np.nan)
    outcome_dates = pd.Series([pd.NaT] * N_BASE_CASES)
    treatment_cost = np.zeros(N_BASE_CASES)

    for i in range(N_BASE_CASES):
        if is_unresolved[i]:
            if is_hospitalized[i] == 1:
                case_statuses.append("Hospitalized_Active")
            elif rng.random() < 0.28:
                case_statuses.append("Lost_to_Followup")
            else:
                case_statuses.append("Home_Isolation_Active")
            # Legitimately NULL outcome_date, recovery_days, and LOS (still open or unrecorded)
            treatment_cost[i] = round(float(rng.uniform(180, 650) if is_hospitalized[i] == 0 else rng.uniform(2200, 7500)), 2)
        else:
            died = rng.random() < death_prob[i]
            if died:
                case_statuses.append("Deceased")
                is_deceased[i] = 1
            else:
                case_statuses.append("Recovered")

            if is_hospitalized[i] == 1:
                los = int(
                    np.clip(
                        round(
                            4.5
                            + 4.5 * is_icu_admitted[i]
                            + max(0.0, age_risk[i]) * 1.6
                            + max(0.0, comorb_risk[i]) * 1.4
                            + rng.normal(0.0, 2.2)
                        ),
                        1,
                        34,
                    )
                )
                length_of_stay[i] = float(los)
                rec_d = int(los + onset_lag[i] + rng.integers(1, 7))
                recovery_days[i] = float(rec_d)
                outcome_dates.iloc[i] = onset_dates[i] + pd.Timedelta(days=rec_d)
                cost_base = 3400 + los * 1150 + is_icu_admitted[i] * 6800 + rng.normal(0, 650)
                treatment_cost[i] = round(float(max(1200.0, cost_base)), 2)
            else:
                # Non-hospitalized resolved: length_of_stay remains legitimately NULL
                rec_d = int(
                    np.clip(
                        round(8.0 + 0.6 * symptom_severity_score[i] - 2.0 * vax_prot[i] + rng.normal(0.0, 2.5)),
                        int(onset_lag[i]) + 1,
                        28,
                    )
                )
                recovery_days[i] = float(rec_d)
                outcome_dates.iloc[i] = onset_dates[i] + pd.Timedelta(days=rec_d)
                treatment_cost[i] = round(float(np.clip(110 + 18 * symptom_severity_score[i] + rng.normal(0, 35), 60, 650)), 2)

    df = pd.DataFrame(
        {
            "case_id": [f"CASE-{i+1:06d}" for i in range(N_BASE_CASES)],
            "report_date": sampled_report_dates.strftime("%Y-%m-%d"),
            "onset_date": onset_dates.strftime("%Y-%m-%d"),
            "outcome_date": outcome_dates.dt.strftime("%Y-%m-%d").fillna(""),
            "facility_id": sampled_fac_ids,
            "variant_id": sampled_variants,
            "cohort_id": sampled_coh_ids,
            "vax_status_id": sampled_vax_ids,
            "transmission_channel": sampled_channels,
            "case_status": case_statuses,
            "symptom_severity_score": symptom_severity_score,
            "viral_load_ct": viral_load_ct,
            "is_hospitalized": is_hospitalized.astype(str),
            "is_icu_admitted": is_icu_admitted.astype(str),
            "is_deceased": is_deceased.astype(str),
            "length_of_stay_days": length_of_stay,
            "recovery_days": recovery_days,
            "treatment_cost_usd": treatment_cost,
        }
    )
    # Sort chronologically for clean readability before fault injection
    df = df.sort_values(["report_date", "case_id"]).reset_index(drop=True)
    return df


def generate_base_daily_testing(
    rng: np.random.Generator,
    dim_fac: pd.DataFrame,
    cases_df: pd.DataFrame,
) -> pd.DataFrame:
    """Generate daily facility testing & ICU capacity logs aligned with case surges."""
    dates = pd.date_range(START_DATE, END_DATE, freq="D")
    wave_weights = compute_daily_wave_weights(dates)
    wave_norm = wave_weights / wave_weights.mean()

    # Pre-count cases by (report_date, facility_id) to align testing positives realistically
    case_counts = cases_df.groupby(["report_date", "facility_id"]).size().to_dict()

    # Dominant variant per date for testing panel tagging
    date_var_map = {d.strftime("%Y-%m-%d"): sample_variant_for_date(d, rng) for d in dates}

    rows = []
    log_num = 1
    for d_idx, dt in enumerate(dates):
        dt_str = dt.strftime("%Y-%m-%d")
        surge = float(wave_norm[d_idx])
        is_wknd = dt.day_of_week >= 5
        for _, fac in dim_fac.iterrows():
            fac_id = fac["facility_id"]
            tier = fac["urban_rural_tier"]
            icu_cap = int(fac["icu_bed_capacity"])
            base_tests = {"Metro": 195, "Urban": 130, "Semi-Urban": 80, "Rural": 45}[tier]
            if is_wknd:
                base_tests = int(base_tests * 0.72)

            tests = int(max(12, round(base_tests * (0.7 + 0.45 * surge) + rng.normal(0, 12))))
            # Positivity rises during waves (~4% baseline to ~22% peak)
            pos_rate = float(np.clip(0.055 * surge + rng.normal(0.015, 0.018), 0.015, 0.34))
            observed_cases = case_counts.get((dt_str, fac_id), 0)
            positives = int(min(tests, max(observed_cases, round(tests * pos_rate))))

            occ_ratio = float(np.clip(0.32 + 0.24 * surge + rng.normal(0, 0.07), 0.12, 0.96))
            icu_occ = int(min(icu_cap, round(icu_cap * occ_ratio)))
            staff = int(max(6, round(icu_cap * (0.85 if not is_wknd else 0.72) + rng.normal(0, 2))))

            rows.append(
                {
                    "testing_log_id": f"TEST-{log_num:06d}",
                    "log_date": dt_str,
                    "facility_id": fac_id,
                    "variant_id": date_var_map[dt_str],
                    "tests_conducted": tests,
                    "positive_tests": positives,
                    "icu_beds_occupied": icu_occ,
                    "staff_on_duty": staff,
                }
            )
            log_num += 1
    return pd.DataFrame(rows)


def inject_faults(
    cases_df: pd.DataFrame,
    testing_df: pd.DataFrame,
    rng: np.random.Generator,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Inject controlled data-quality anomalies and emit an exact manifest."""
    cases = cases_df.copy()
    testing = testing_df.copy()
    manifest = []

    n = len(cases)
    # Count legitimate NULLs BEFORE injecting faults
    legit_null_los = int(cases["length_of_stay_days"].isna().sum())
    legit_null_outcome = int((cases["outcome_date"] == "").sum())
    manifest.append(("legitimate_empty_los_non_hospitalized", "raw_cases.csv", legit_null_los))
    manifest.append(("legitimate_empty_outcome_unresolved", "raw_cases.csv", legit_null_outcome))

    # 1. Missing values in non-key fields
    miss_ct_idx = rng.choice(n, size=240, replace=False)
    cases.loc[miss_ct_idx, "viral_load_ct"] = np.nan
    manifest.append(("missing_viral_load_ct", "raw_cases.csv", 240))

    miss_sev_idx = rng.choice(n, size=150, replace=False)
    cases.loc[miss_sev_idx, "symptom_severity_score"] = np.nan
    manifest.append(("missing_symptom_severity_score", "raw_cases.csv", 150))

    miss_ch_idx = rng.choice(n, size=140, replace=False)
    cases.loc[miss_ch_idx, "transmission_channel"] = ""
    manifest.append(("missing_transmission_channel", "raw_cases.csv", 140))

    # 2. Inconsistent category labels (case, spaces, spelling)
    avail_ch = cases.index[cases["transmission_channel"] != ""].to_numpy()
    inc_ch_idx = rng.choice(avail_ch, size=180, replace=False)
    dirty_ch_map = {
        "Household": " household ",
        "Workplace/School": "WORKPLACE/SCHOOL",
        "Community/Transit": "Comunity/Transit",
        "Healthcare-Associated": "healthcare associated",
        "Travel-Imported": "Travel Imported ",
    }
    for idx in inc_ch_idx:
        orig = cases.at[idx, "transmission_channel"]
        cases.at[idx, "transmission_channel"] = dirty_ch_map.get(orig, orig.lower())
    manifest.append(("inconsistent_channel_labels", "raw_cases.csv", 180))

    inc_st_idx = rng.choice(n, size=140, replace=False)
    dirty_st_map = {
        "Recovered": "recovered ",
        "Deceased": " DECEASED",
        "Hospitalized_Active": "hospitalized active",
        "Home_Isolation_Active": "home_isolation_active",
        "Lost_to_Followup": "Lost to Follow-up",
    }
    for idx in inc_st_idx:
        orig = cases.at[idx, "case_status"]
        cases.at[idx, "case_status"] = dirty_st_map.get(orig, orig.lower())
    manifest.append(("inconsistent_status_labels", "raw_cases.csv", 140))

    # 3. Invalid categorical values
    avail_ch2 = cases.index[~cases.index.isin(miss_ch_idx) & ~cases.index.isin(inc_ch_idx)].to_numpy()
    inv_ch_idx = rng.choice(avail_ch2, size=75, replace=False)
    cases.loc[inv_ch_idx, "transmission_channel"] = rng.choice(["UNKNOWN_CODE", "ERR_99", "UNDEFINED_SRC"], size=75)
    manifest.append(("invalid_transmission_channel", "raw_cases.csv", 75))

    # 4. Incorrect/mixed date formats (YYYY/MM/DD and DD-Mon-YYYY)
    date_fmt_idx = rng.choice(n, size=220, replace=False)
    for k, idx in enumerate(date_fmt_idx):
        dt = pd.to_datetime(cases.at[idx, "report_date"])
        cases.at[idx, "report_date"] = dt.strftime("%Y/%m/%d") if k % 2 == 0 else dt.strftime("%d-%b-%Y")
    manifest.append(("non_standard_report_date_format", "raw_cases.csv", 220))

    # 5. Reversed dates (outcome_date earlier than report_date) and negative durations
    resolved_idx = cases.index[cases["outcome_date"] != ""].to_numpy()
    rev_date_idx = rng.choice(resolved_idx, size=65, replace=False)
    for idx in rev_date_idx:
        rep_dt = pd.to_datetime(cases.at[idx, "report_date"])
        cases.at[idx, "outcome_date"] = (rep_dt - pd.Timedelta(days=int(rng.integers(2, 10)))).strftime("%Y-%m-%d")
    manifest.append(("outcome_date_earlier_than_report_date", "raw_cases.csv", 65))

    hosp_los_idx = cases.index[cases["length_of_stay_days"].notna()].to_numpy()
    neg_los_idx = rng.choice(hosp_los_idx, size=45, replace=False)
    cases.loc[neg_los_idx, "length_of_stay_days"] = -rng.integers(1, 8, size=45).astype(float)
    manifest.append(("negative_length_of_stay_days", "raw_cases.csv", 45))

    # 6. Impossible numeric values (Ct <= 0 or > 45, negative/extreme cost, out-of-range severity)
    avail_ct = cases.index[cases["viral_load_ct"].notna()].to_numpy()
    bad_ct_idx = rng.choice(avail_ct, size=90, replace=False)
    cases.loc[bad_ct_idx, "viral_load_ct"] = rng.choice([-5.0, 0.0, 99.9, 145.0], size=90)
    manifest.append(("impossible_viral_load_ct", "raw_cases.csv", 90))

    bad_cost_idx = rng.choice(n, size=55, replace=False)
    cases.loc[bad_cost_idx, "treatment_cost_usd"] = rng.choice([-450.0, -120.0, 999999.99], size=55)
    manifest.append(("impossible_treatment_cost", "raw_cases.csv", 55))

    avail_sev = cases.index[cases["symptom_severity_score"].notna()].to_numpy()
    bad_sev_idx = rng.choice(avail_sev, size=50, replace=False)
    cases.loc[bad_sev_idx, "symptom_severity_score"] = rng.choice([-2.0, 15.0, 22.0], size=50)
    manifest.append(("impossible_symptom_severity", "raw_cases.csv", 50))

    # 7. Inconsistent flag encodings (Y/N/Yes/No/True/False)
    flag_idx = rng.choice(n, size=400, replace=False)
    enc_1 = ["Y", "Yes", "true", "TRUE"]
    enc_0 = ["N", "No", "false", "FALSE"]
    for k, col in enumerate(["is_hospitalized", "is_icu_admitted", "is_deceased"]):
        sub_idx = flag_idx[k::3]
        for j, idx in enumerate(sub_idx):
            val = cases.at[idx, col]
            cases.at[idx, col] = enc_1[j % len(enc_1)] if val == "1" else enc_0[j % len(enc_0)]
    manifest.append(("inconsistent_boolean_flag_encoding", "raw_cases.csv", 400))

    # 8. Orphan foreign keys in raw_cases.csv (quarantined during cleaning)
    orphan_idx = rng.choice(n, size=60, replace=False)
    cases.loc[orphan_idx[:25], "facility_id"] = "FAC-999"
    cases.loc[orphan_idx[25:45], "variant_id"] = "VAR-99"
    cases.loc[orphan_idx[45:], "cohort_id"] = "COH-999"
    manifest.append(("orphan_foreign_keys_cases", "raw_cases.csv", 60))

    # 9. Duplicate case_id records (120 exact + 60 near-duplicates)
    dup_exact_idx = rng.choice(n, size=120, replace=False)
    dup_exact = cases.iloc[dup_exact_idx].copy()
    dup_near_idx = rng.choice(n, size=60, replace=False)
    dup_near = cases.iloc[dup_near_idx].copy()
    dup_near["case_id"] = dup_near["case_id"].astype(str) + " "
    cases = pd.concat([cases, dup_exact, dup_near], ignore_index=True)
    manifest.append(("duplicate_case_records", "raw_cases.csv", 180))

    # --- Faults in raw_daily_testing.csv ---
    nt = len(testing)
    t_neg_idx = rng.choice(nt, size=35, replace=False)
    testing.loc[t_neg_idx, "tests_conducted"] = -rng.integers(5, 30, size=35)
    manifest.append(("negative_tests_conducted", "raw_daily_testing.csv", 35))

    avail_t = testing.index[~testing.index.isin(t_neg_idx)].to_numpy()
    t_pos_gt_idx = rng.choice(avail_t, size=40, replace=False)
    testing.loc[t_pos_gt_idx, "positive_tests"] = testing.loc[t_pos_gt_idx, "tests_conducted"] + 25
    manifest.append(("positive_tests_exceeds_conducted", "raw_daily_testing.csv", 40))

    t_orp_idx = rng.choice(nt, size=25, replace=False)
    testing.loc[t_orp_idx, "facility_id"] = "FAC-999"
    manifest.append(("orphan_foreign_keys_testing", "raw_daily_testing.csv", 25))

    t_dup_idx = rng.choice(nt, size=70, replace=False)
    testing = pd.concat([testing, testing.iloc[t_dup_idx].copy()], ignore_index=True)
    manifest.append(("duplicate_testing_logs", "raw_daily_testing.csv", 70))

    manifest_df = pd.DataFrame(manifest, columns=["issue", "source_file", "rows_injected"])
    return cases, testing, manifest_df


def main() -> None:
    """Run full synthetic dataset generation and export raw CSVs + manifest."""
    random.seed(RANDOM_SEED)
    rng = np.random.default_rng(RANDOM_SEED)

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    dim_fac = build_dim_region_facility()
    dim_var = build_dim_pathogen_variant()
    dim_coh = build_dim_patient_cohort()
    dim_vax = build_dim_vaccination_status()

    base_cases = generate_base_cases(rng, dim_fac, dim_var, dim_coh, dim_vax)
    base_testing = generate_base_daily_testing(rng, dim_fac, base_cases)

    raw_cases, raw_testing, manifest_df = inject_faults(base_cases, base_testing, rng)

    dim_fac.to_csv(RAW_DIR / "raw_dim_region_facility.csv", index=False)
    dim_var.to_csv(RAW_DIR / "raw_dim_pathogen_variant.csv", index=False)
    dim_coh.to_csv(RAW_DIR / "raw_dim_patient_cohort.csv", index=False)
    dim_vax.to_csv(RAW_DIR / "raw_dim_vaccination_status.csv", index=False)
    raw_cases.to_csv(RAW_DIR / "raw_cases.csv", index=False)
    raw_testing.to_csv(RAW_DIR / "raw_daily_testing.csv", index=False)
    manifest_df.to_csv(REPORTS_DIR / "injected_issues_manifest.csv", index=False)

    print(f"Generated raw tables in: {RAW_DIR}")
    print(f"  raw_cases.csv rows: {len(raw_cases)}")
    print(f"  raw_daily_testing.csv rows: {len(raw_testing)}")
    print(f"Saved fault manifest to: {REPORTS_DIR / 'injected_issues_manifest.csv'}")


if __name__ == "__main__":
    main()
