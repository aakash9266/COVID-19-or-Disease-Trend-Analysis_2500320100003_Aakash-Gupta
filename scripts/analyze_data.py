"""
Epidemiological Analysis, KPI Computation & Visualization Pipeline.

Reads cleaned star-schema tables exclusively from data/clean/, computes
standardized KPIs with zero-division protection, generates 7 publication-grade
charts in reports/charts/, trains an optional clearly-labeled baseline
association classifier, and exports results to reports/kpis.json.
"""

import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    classification_report,
    precision_recall_fscore_support,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
REPORTS_DIR = PROJECT_ROOT / "reports"
CHARTS_DIR = REPORTS_DIR / "charts"

sns.set_theme(style="whitegrid", context="notebook")
PALETTE = ["#1D4E89", "#00A896", "#F77F00", "#D62828", "#6C757D", "#4EA8DE"]


def safe_pct(numerator: float, denominator: float) -> float | None:
    """Compute percentage safely without dividing by zero."""
    if denominator is None or denominator == 0 or pd.isna(denominator):
        return None
    return round(float((numerator / denominator) * 100.0), 2)


def load_clean_tables() -> tuple[pd.DataFrame, pd.DataFrame, dict[str, pd.DataFrame]]:
    """Load cleaned dimension and fact tables and create an enriched case dataframe."""
    dim_date = pd.read_csv(CLEAN_DIR / "dim_date.csv", keep_default_na=False)
    dim_fac = pd.read_csv(CLEAN_DIR / "dim_region_facility.csv", keep_default_na=False)
    dim_var = pd.read_csv(CLEAN_DIR / "dim_pathogen_variant.csv", keep_default_na=False)
    dim_coh = pd.read_csv(CLEAN_DIR / "dim_patient_cohort.csv", keep_default_na=False)
    dim_vax = pd.read_csv(CLEAN_DIR / "dim_vaccination_status.csv", keep_default_na=False)
    cases = pd.read_csv(CLEAN_DIR / "fact_disease_cases.csv", parse_dates=["report_date", "onset_date", "outcome_date"])
    testing = pd.read_csv(CLEAN_DIR / "fact_daily_testing.csv", parse_dates=["log_date"])

    enriched = (
        cases.merge(dim_fac, on="facility_id", how="left")
        .merge(dim_var, on="variant_id", how="left")
        .merge(dim_coh, on="cohort_id", how="left")
        .merge(dim_vax, on="vax_status_id", how="left")
        .merge(
            dim_date[["date_key", "year", "quarter", "month_num", "month_name", "epi_season"]],
            left_on="report_date_key",
            right_on="date_key",
            how="left",
        )
    )
    enriched["year_month"] = enriched["report_date"].dt.to_period("M").astype(str)

    testing_enriched = testing.merge(dim_fac, on="facility_id", how="left").merge(dim_var, on="variant_id", how="left")
    testing_enriched["year_month"] = testing_enriched["log_date"].dt.to_period("M").astype(str)

    dims = {
        "dim_date": dim_date,
        "dim_fac": dim_fac,
        "dim_var": dim_var,
        "dim_coh": dim_coh,
        "dim_vax": dim_vax,
    }
    return enriched, testing_enriched, dims


def compute_kpis(df: pd.DataFrame, testing: pd.DataFrame, dim_fac: pd.DataFrame) -> dict:
    """Calculate all epidemiological KPIs and segment breakdowns."""
    total_cases = int(len(df))
    hosp_cases = int(df["is_hospitalized"].sum())
    icu_cases = int(df["is_icu_admitted"].sum())

    resolved_df = df[df["case_status"].isin(["Recovered", "Deceased"])]
    resolved_cases = int(len(resolved_df))
    recovered_cases = int((df["case_status"] == "Recovered").sum())
    deceased_cases = int((df["case_status"] == "Deceased").sum())
    unresolved_cases = int(total_cases - resolved_cases)

    los_valid = df["length_of_stay_days"].dropna()
    rec_valid = df["recovery_days"].dropna()
    cost_valid = df["treatment_cost_usd"].dropna()
    ct_valid = df["viral_load_ct"].dropna()

    total_tests = int(testing["tests_conducted"].dropna().sum())
    total_positives = int(testing["positive_tests"].dropna().sum())

    total_pop = int(dim_fac["catchment_population"].sum())
    incidence_per_100k = round(float((total_cases / total_pop) * 100000.0), 2) if total_pop > 0 else None

    # Daily 7-day rolling trend
    daily = df.groupby("report_date").size().rename("daily_cases").reset_index().sort_values("report_date")
    daily["rolling_7d"] = daily["daily_cases"].rolling(7, min_periods=1).mean()
    peak_day_row = daily.loc[daily["rolling_7d"].idxmax()]

    # Monthly trend & MoM change
    monthly = df.groupby("year_month").size().rename("cases").reset_index().sort_values("year_month")
    monthly["prev_cases"] = monthly["cases"].shift(1)
    monthly["mom_change_pct"] = np.where(
        monthly["prev_cases"].notna() & (monthly["prev_cases"] > 0),
        ((monthly["cases"] - monthly["prev_cases"]) / monthly["prev_cases"]) * 100.0,
        np.nan,
    )
    latest_month_row = monthly.iloc[-1]
    peak_month_row = monthly.loc[monthly["cases"].idxmax()]
    max_mom_row = monthly.loc[monthly["mom_change_pct"].idxmax()]

    # Top pathogen & variant share
    var_counts = df.groupby(["disease_name", "variant_name"]).size().reset_index(name="cases").sort_values("cases", ascending=False)
    top_var = var_counts.iloc[0]

    # Vaccination comparison
    vax_summary = {}
    for tier, grp in df.groupby("vaccination_tier"):
        res_g = grp[grp["case_status"].isin(["Recovered", "Deceased"])]
        dec_g = int((res_g["case_status"] == "Deceased").sum())
        vax_summary[tier] = {
            "cases": int(len(grp)),
            "hospitalization_rate_pct": safe_pct(grp["is_hospitalized"].sum(), len(grp)),
            "resolved_cfr_pct": safe_pct(dec_g, len(res_g)),
            "avg_severity": round(float(grp["symptom_severity_score"].mean()), 2),
        }

    # Age group comparison
    age_summary = {}
    for age, grp in df.groupby("age_group"):
        res_g = grp[grp["case_status"].isin(["Recovered", "Deceased"])]
        dec_g = int((res_g["case_status"] == "Deceased").sum())
        age_summary[age] = {
            "cases": int(len(grp)),
            "hospitalization_rate_pct": safe_pct(grp["is_hospitalized"].sum(), len(grp)),
            "resolved_cfr_pct": safe_pct(dec_g, len(res_g)),
            "avg_los_days": round(float(grp["length_of_stay_days"].mean()), 2) if grp["length_of_stay_days"].notna().any() else None,
            "median_los_days": round(float(grp["length_of_stay_days"].median()), 2) if grp["length_of_stay_days"].notna().any() else None,
        }

    # Regional incidence & positivity
    reg_cases = df.groupby("region_name").agg(
        cases=("case_id", "count"),
        hospitalized=("is_hospitalized", "sum"),
        deceased=("is_deceased", "sum"),
    )
    reg_pop = dim_fac.groupby("region_name")["catchment_population"].sum()
    reg_test = testing.groupby("region_name").agg(
        tests=("tests_conducted", "sum"),
        positives=("positive_tests", "sum"),
    )
    region_summary = {}
    for reg in reg_cases.index:
        c_cnt = int(reg_cases.loc[reg, "cases"])
        pop = int(reg_pop.loc[reg])
        t_cnt = float(reg_test.loc[reg, "tests"])
        p_cnt = float(reg_test.loc[reg, "positives"])
        region_summary[reg] = {
            "cases": c_cnt,
            "catchment_population": pop,
            "incidence_per_100k": round(float((c_cnt / pop) * 100000.0), 2) if pop > 0 else None,
            "hospitalization_rate_pct": safe_pct(reg_cases.loc[reg, "hospitalized"], c_cnt),
            "test_positivity_rate_pct": safe_pct(p_cnt, t_cnt),
        }

    # Facility testing positivity extremes
    fac_test = testing.groupby(["facility_id", "facility_name", "region_name", "urban_rural_tier"]).agg(
        tests=("tests_conducted", "sum"),
        positives=("positive_tests", "sum"),
    ).reset_index()
    fac_test["positivity_pct"] = (fac_test["positives"] / fac_test["tests"]) * 100.0
    fac_test = fac_test.sort_values("positivity_pct", ascending=False)

    return {
        "metadata": {
            "source": "Synthetic ANPHSN Surveillance Clean Dataset (data/clean/)",
            "date_window": f"{df['report_date'].min().strftime('%Y-%m-%d')} to {df['report_date'].max().strftime('%Y-%m-%d')}",
            "disclaimer": "Analytics computed strictly on synthetic data; not clinical guidance.",
        },
        "headline_kpis": {
            "total_confirmed_cases": total_cases,
            "hospitalized_cases": hosp_cases,
            "hospitalization_rate_pct": safe_pct(hosp_cases, total_cases),
            "icu_admitted_cases": icu_cases,
            "icu_rate_among_hospitalized_pct": safe_pct(icu_cases, hosp_cases),
            "icu_rate_overall_pct": safe_pct(icu_cases, total_cases),
            "resolved_cases": resolved_cases,
            "unresolved_active_or_lost_cases": unresolved_cases,
            "recovered_cases": recovered_cases,
            "deceased_cases": deceased_cases,
            "resolved_case_fatality_rate_pct": safe_pct(deceased_cases, resolved_cases),
            "resolved_recovery_rate_pct": safe_pct(recovered_cases, resolved_cases),
            "total_tests_conducted": total_tests,
            "total_positive_tests": total_positives,
            "test_positivity_rate_pct": safe_pct(total_positives, total_tests),
            "avg_length_of_stay_days": round(float(los_valid.mean()), 2),
            "median_length_of_stay_days": round(float(los_valid.median()), 2),
            "avg_recovery_days": round(float(rec_valid.mean()), 2),
            "median_recovery_days": round(float(rec_valid.median()), 2),
            "avg_viral_load_ct": round(float(ct_valid.mean()), 2),
            "avg_treatment_cost_usd": round(float(cost_valid.mean()), 2),
            "median_treatment_cost_usd": round(float(cost_valid.median()), 2),
            "catchment_population_total": total_pop,
            "incidence_per_100k_population": incidence_per_100k,
            "top_variant_name": f"{top_var['disease_name']} - {top_var['variant_name']}",
            "top_variant_cases": int(top_var["cases"]),
            "top_variant_share_pct": safe_pct(top_var["cases"], total_cases),
            "peak_7d_rolling_daily_cases": round(float(peak_day_row["rolling_7d"]), 2),
            "peak_7d_rolling_date": peak_day_row["report_date"].strftime("%Y-%m-%d"),
            "peak_month": str(peak_month_row["year_month"]),
            "peak_month_cases": int(peak_month_row["cases"]),
            "latest_month": str(latest_month_row["year_month"]),
            "latest_month_cases": int(latest_month_row["cases"]),
            "latest_mom_change_pct": round(float(latest_month_row["mom_change_pct"]), 2),
            "highest_mom_growth_month": str(max_mom_row["year_month"]),
            "highest_mom_growth_pct": round(float(max_mom_row["mom_change_pct"]), 2),
        },
        "vaccination_breakdown": vax_summary,
        "age_group_breakdown": age_summary,
        "region_breakdown": region_summary,
        "top_5_positivity_facilities": fac_test.head(5).round(2).to_dict(orient="records"),
        "bottom_5_positivity_facilities": fac_test.tail(5).round(2).to_dict(orient="records"),
    }


def generate_charts(df: pd.DataFrame, testing: pd.DataFrame, dim_fac: pd.DataFrame) -> dict:
    """Create 7 analytical charts in reports/charts/ and return baseline model metrics."""
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Trend Over Time: Daily cases + 7-day rolling avg + monthly positivity
    daily = df.groupby("report_date").size().rename("daily_cases").reset_index().sort_values("report_date")
    daily["rolling_7d"] = daily["daily_cases"].rolling(7, min_periods=1).mean()
    daily_test = testing.groupby("log_date").agg(tests=("tests_conducted", "sum"), pos=("positive_tests", "sum")).reset_index()
    daily_test["pos_rate"] = (daily_test["pos"] / daily_test["tests"]) * 100.0
    daily_test["pos_7d"] = daily_test["pos_rate"].rolling(7, min_periods=1).mean()

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 7.5), sharex=True, gridspec_kw={"height_ratios": [2, 1]})
    ax1.bar(daily["report_date"], daily["daily_cases"], color="#A9D6E5", alpha=0.65, width=1.0, label="Daily Reported Cases")
    ax1.plot(daily["report_date"], daily["rolling_7d"], color="#1D4E89", linewidth=2.2, label="7-Day Rolling Average")
    ax1.set_title("24-Month Respiratory Disease Trend & 7-Day Rolling Average (2024–2025)", fontsize=13, fontweight="bold")
    ax1.set_ylabel("Confirmed Cases / Day")
    ax1.legend(loc="upper right")

    ax2.plot(daily_test["log_date"], daily_test["pos_7d"], color="#D62828", linewidth=2.0, label="7-Day Rolling Test Positivity (%)")
    ax2.fill_between(daily_test["log_date"], daily_test["pos_7d"], color="#D62828", alpha=0.12)
    ax2.set_ylabel("Positivity Rate (%)")
    ax2.set_xlabel("Report Date")
    ax2.legend(loc="upper right")
    ax2.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    plt.xticks(rotation=30)
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / "01_daily_weekly_trend_rolling_avg.png", dpi=150)
    plt.close(fig)

    # 2. Distribution by Disease & Variant over Time (Stacked Monthly + Horizontal Bar)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2), gridspec_kw={"width_ratios": [1.1, 1.5]})
    var_cnt = df.groupby(["variant_name", "disease_name"]).size().reset_index(name="cases").sort_values("cases", ascending=True)
    colors_bar = [PALETTE[0] if d == "COVID-19" else (PALETTE[2] if d == "Influenza-A" else PALETTE[3]) for d in var_cnt["disease_name"]]
    bars = ax1.barh(var_cnt["variant_name"], var_cnt["cases"], color=colors_bar)
    ax1.set_title("Total Cases by Pathogen Variant", fontsize=12, fontweight="bold")
    ax1.set_xlabel("Confirmed Cases")
    for bar, val in zip(bars, var_cnt["cases"]):
        ax1.text(val + 60, bar.get_y() + bar.get_height() / 2, f"{val:,} ({val/len(df)*100:.1f}%)", va="center", fontsize=9)
    ax1.set_xlim(0, var_cnt["cases"].max() * 1.25)

    monthly_var = df.groupby(["year_month", "variant_name"]).size().unstack(fill_value=0)
    monthly_var.plot(kind="bar", stacked=True, ax=ax2, colormap="tab10", width=0.8)
    ax2.set_title("Monthly Variant Circulation & Replacement (2024–2025)", fontsize=12, fontweight="bold")
    ax2.set_xlabel("Year-Month")
    ax2.set_ylabel("Confirmed Cases")
    ax2.legend(title="Variant", bbox_to_anchor=(1.01, 1), loc="upper left", fontsize=8)
    plt.setp(ax2.get_xticklabels(), rotation=45, ha="right", fontsize=8)
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / "02_pathogen_variant_distribution.png", dpi=150)
    plt.close(fig)

    # 3. Primary Rates by Key Segment (Vaccination Tier & Age Group)
    vax_order = ["Unvaccinated", "Partial", "Fully Vaccinated", "Boosted"]
    age_order = ["0-17", "18-34", "35-49", "50-64", "65+"]

    vax_rates = []
    for t in vax_order:
        sub = df[df["vaccination_tier"] == t]
        res = sub[sub["case_status"].isin(["Recovered", "Deceased"])]
        vax_rates.append({
            "tier": t,
            "Hospitalization Rate (%)": sub["is_hospitalized"].mean() * 100.0,
            "Resolved CFR (%)": (res["case_status"] == "Deceased").mean() * 100.0,
        })
    vax_df = pd.DataFrame(vax_rates)

    age_rates = []
    for a in age_order:
        sub = df[df["age_group"] == a]
        res = sub[sub["case_status"].isin(["Recovered", "Deceased"])]
        age_rates.append({
            "age": a,
            "Hospitalization Rate (%)": sub["is_hospitalized"].mean() * 100.0,
            "Resolved CFR (%)": (res["case_status"] == "Deceased").mean() * 100.0,
        })
    age_df = pd.DataFrame(age_rates)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2))
    x = np.arange(len(vax_df))
    w = 0.36
    ax1.bar(x - w / 2, vax_df["Hospitalization Rate (%)"], width=w, color=PALETTE[0], label="Hospitalization Rate (%)")
    ax1.bar(x + w / 2, vax_df["Resolved CFR (%)"], width=w, color=PALETTE[3], label="Resolved CFR (%)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(vax_df["tier"], rotation=15)
    ax1.set_title("Hospitalization & CFR by Vaccination Tier", fontsize=12, fontweight="bold")
    ax1.set_ylabel("Rate (%)")
    ax1.legend()
    for i, (h, c) in enumerate(zip(vax_df["Hospitalization Rate (%)"], vax_df["Resolved CFR (%)"])):
        ax1.text(i - w / 2, h + 0.3, f"{h:.1f}%", ha="center", fontsize=8.5)
        ax1.text(i + w / 2, c + 0.3, f"{c:.1f}%", ha="center", fontsize=8.5)

    x2 = np.arange(len(age_df))
    ax2.bar(x2 - w / 2, age_df["Hospitalization Rate (%)"], width=w, color=PALETTE[1], label="Hospitalization Rate (%)")
    ax2.bar(x2 + w / 2, age_df["Resolved CFR (%)"], width=w, color=PALETTE[3], label="Resolved CFR (%)")
    ax2.set_xticks(x2)
    ax2.set_xticklabels(age_df["age"])
    ax2.set_title("Hospitalization & CFR by Age Group", fontsize=12, fontweight="bold")
    ax2.set_ylabel("Rate (%)")
    ax2.legend()
    for i, (h, c) in enumerate(zip(age_df["Hospitalization Rate (%)"], age_df["Resolved CFR (%)"])):
        ax2.text(i - w / 2, h + 0.4, f"{h:.1f}%", ha="center", fontsize=8.5)
        ax2.text(i + w / 2, c + 0.4, f"{c:.1f}%", ha="center", fontsize=8.5)
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / "03_hospitalization_cfr_by_vaccination_age.png", dpi=150)
    plt.close(fig)

    # 4. Distribution of Key Numeric Measures Split by Outcome
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2))
    hosp_los = df[df["length_of_stay_days"].notna()].copy()
    hosp_los["Care Level"] = np.where(hosp_los["is_icu_admitted"] == 1, "ICU Admitted", "General Ward")
    sns.boxplot(data=hosp_los, x="Care Level", y="length_of_stay_days", hue="Care Level", palette=[PALETTE[0], PALETTE[3]], legend=False, ax=ax1)
    ax1.set_title("Hospital Length of Stay (LOS) by ICU Admission", fontsize=12, fontweight="bold")
    ax1.set_ylabel("Length of Stay (Days)")
    ax1.set_xlabel("Inpatient Care Tier")

    df_ct = df[df["viral_load_ct"].notna()].copy()
    df_ct["Hospitalized"] = np.where(df_ct["is_hospitalized"] == 1, "Hospitalized", "Outpatient")
    sns.histplot(data=df_ct, x="viral_load_ct", hue="Hospitalized", kde=True, stat="density", common_norm=False, palette=[PALETTE[1], PALETTE[3]], ax=ax2)
    ax2.set_title("PCR Viral Load (Ct) Distribution by Hospitalization", fontsize=12, fontweight="bold")
    ax2.set_xlabel("Viral Load Ct (Lower = Higher Viral Load)")
    ax2.set_ylabel("Density")
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / "04_los_severity_by_outcome.png", dpi=150)
    plt.close(fig)

    # 5. Top 5 and Bottom 5 Sentinel Facilities by Positivity + Regional Incidence per 100k
    fac_test = testing.groupby(["facility_name", "region_name"]).agg(
        tests=("tests_conducted", "sum"),
        pos=("positive_tests", "sum"),
    ).reset_index()
    fac_test["positivity_pct"] = (fac_test["pos"] / fac_test["tests"]) * 100.0
    fac_sorted = fac_test.sort_values("positivity_pct", ascending=False)
    top_bot = pd.concat([fac_sorted.head(5), fac_sorted.tail(5)]).sort_values("positivity_pct", ascending=True)
    top_bot["group"] = ["Bottom 5" if v < fac_sorted["positivity_pct"].median() else "Top 5" for v in top_bot["positivity_pct"]]

    reg_inc = df.groupby("region_name").size().rename("cases").reset_index()
    reg_pop = dim_fac.groupby("region_name")["catchment_population"].sum().reset_index()
    reg_inc = reg_inc.merge(reg_pop, on="region_name")
    reg_inc["inc_100k"] = (reg_inc["cases"] / reg_inc["catchment_population"]) * 100000.0
    reg_inc = reg_inc.sort_values("inc_100k", ascending=True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.5))
    colors_tb = [PALETTE[1] if g == "Bottom 5" else PALETTE[3] for g in top_bot["group"]]
    ax1.barh(top_bot["facility_name"], top_bot["positivity_pct"], color=colors_tb)
    ax1.set_title("Top 5 & Bottom 5 Facilities by Test Positivity Rate (%)", fontsize=12, fontweight="bold")
    ax1.set_xlabel("Test Positivity Rate (%)")
    for idx, val in enumerate(top_bot["positivity_pct"]):
        ax1.text(val + 0.15, idx, f"{val:.2f}%", va="center", fontsize=8.5)
    ax1.set_xlim(0, top_bot["positivity_pct"].max() * 1.18)

    ax2.barh(reg_inc["region_name"], reg_inc["inc_100k"], color=PALETTE[0])
    ax2.set_title("Cumulative Incidence Rate per 100,000 Population by Region", fontsize=12, fontweight="bold")
    ax2.set_xlabel("Cases per 100,000 Residents")
    for idx, val in enumerate(reg_inc["inc_100k"]):
        ax2.text(val + 4, idx, f"{val:.1f}", va="center", fontsize=9)
    ax2.set_xlim(0, reg_inc["inc_100k"].max() * 1.18)
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / "05_top_bottom_facilities_positivity_los.png", dpi=150)
    plt.close(fig)

    # 6. Relationship View: Age x Vaccination Hospitalization Heatmap + Correlation Heatmap
    pivot_hosp = (
        df.pivot_table(index="age_group", columns="vaccination_tier", values="is_hospitalized", aggfunc="mean")
        .reindex(index=age_order, columns=vax_order)
        * 100.0
    )
    num_cols = [
        "symptom_severity_score",
        "viral_load_ct",
        "is_hospitalized",
        "is_icu_admitted",
        "is_deceased",
        "length_of_stay_days",
        "treatment_cost_usd",
    ]
    corr = df[num_cols].corr()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.4))
    sns.heatmap(pivot_hosp, annot=True, fmt=".1f", cmap="YlOrRd", cbar_kws={"label": "Hospitalization Rate (%)"}, ax=ax1)
    ax1.set_title("Hospitalization Rate (%) by Age Group × Vaccination Tier", fontsize=12, fontweight="bold")
    ax1.set_xlabel("Vaccination Tier")
    ax1.set_ylabel("Age Group")

    sns.heatmap(corr, annot=True, fmt=".2f", cmap="coolwarm", center=0, vmin=-1, vmax=1, ax=ax2)
    ax2.set_title("Clinical Metrics Correlation Matrix", fontsize=12, fontweight="bold")
    plt.setp(ax2.get_xticklabels(), rotation=35, ha="right", fontsize=8.5)
    plt.setp(ax2.get_yticklabels(), fontsize=8.5)
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / "06_age_vax_heatmap_and_correlations.png", dpi=150)
    plt.close(fig)

    # 7. Optional Stretch: Baseline Association Model (Logistic Regression with class_weight='balanced')
    model_cols = [
        "age_group",
        "comorbidity_tier",
        "vaccination_tier",
        "disease_name",
        "urban_rural_tier",
        "transmission_channel",
        "symptom_severity_score",
        "viral_load_ct",
    ]
    X = df[model_cols].copy()
    y = df["is_hospitalized"].astype(int)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=42, stratify=y)

    cat_features = ["age_group", "comorbidity_tier", "vaccination_tier", "disease_name", "urban_rural_tier", "transmission_channel"]
    num_features = ["symptom_severity_score", "viral_load_ct"]

    preproc = ColumnTransformer(
        transformers=[
            ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]), num_features),
            ("cat", OneHotEncoder(handle_unknown="ignore"), cat_features),
        ]
    )
    clf = Pipeline(
        steps=[
            ("prep", preproc),
            ("lr", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42)),
        ]
    )
    clf.fit(X_train, y_train)
    y_prob = clf.predict_proba(X_test)[:, 1]
    y_pred = clf.predict(X_test)

    prec, rec, f1, _ = precision_recall_fscore_support(y_test, y_pred, average="binary", zero_division=0)
    roc_auc = float(roc_auc_score(y_test, y_prob))
    pr_auc = float(average_precision_score(y_test, y_prob))

    feat_names = num_features + list(clf.named_steps["prep"].named_transformers_["cat"].get_feature_names_out(cat_features))
    coefs = clf.named_steps["lr"].coef_[0]
    coef_df = pd.DataFrame({"feature": feat_names, "coef": coefs}).sort_values("coef", key=np.abs, ascending=False).head(12)
    coef_df = coef_df.sort_values("coef", ascending=True)

    fig, ax = plt.subplots(figsize=(10.5, 5.5))
    c_bars = [PALETTE[3] if v > 0 else PALETTE[1] for v in coef_df["coef"]]
    ax.barh(coef_df["feature"], coef_df["coef"], color=c_bars)
    ax.axvline(0, color="#333333", linewidth=1)
    ax.set_title(
        f"Optional Baseline Model: Top Hospitalization Associations (Synthetic Data Only)\n"
        f"Balanced Logistic Regression | Precision={prec:.2f}, Recall={rec:.2f}, PR-AUC={pr_auc:.2f}, ROC-AUC={roc_auc:.2f}",
        fontsize=11,
        fontweight="bold",
    )
    ax.set_xlabel("Standardized Log-Odds Coefficient (+ Increases / - Decreases Association)")
    fig.text(
        0.5,
        0.01,
        "Disclaimer: Describes statistical associations in synthetic data only; must NOT be used for decisions about individuals.",
        ha="center",
        fontsize=8.5,
        style="italic",
        color="#555555",
    )
    plt.tight_layout(rect=[0, 0.04, 1, 1])
    fig.savefig(CHARTS_DIR / "07_optional_baseline_model_associations.png", dpi=150)
    plt.close(fig)

    return {
        "note": "Optional baseline stretch model describing associations in synthetic data only; not for individual clinical decisions.",
        "model": "LogisticRegression(class_weight='balanced')",
        "test_size": int(len(y_test)),
        "positive_class_rate_pct": round(float(y_test.mean() * 100.0), 2),
        "precision": round(float(prec), 4),
        "recall": round(float(rec), 4),
        "f1_score": round(float(f1), 4),
        "pr_auc": round(pr_auc, 4),
        "roc_auc": round(roc_auc, 4),
        "top_associations": [
            {"feature": row["feature"], "log_odds_coef": round(float(row["coef"]), 4)}
            for _, row in coef_df.iloc[::-1].iterrows()
        ],
    }


def main() -> None:
    """Execute full KPI computation and chart generation from cleaned data."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    df, testing, dims = load_clean_tables()
    kpis = compute_kpis(df, testing, dims["dim_fac"])
    model_metrics = generate_charts(df, testing, dims["dim_fac"])
    kpis["optional_baseline_model"] = model_metrics

    with open(REPORTS_DIR / "kpis.json", "w", encoding="utf-8") as f:
        json.dump(kpis, f, indent=2)

    print("Analysis completed successfully.")
    print(f"  Saved KPI summary: {REPORTS_DIR / 'kpis.json'}")
    print(f"  Saved 7 charts in: {CHARTS_DIR}")
    print(f"  Headline: {kpis['headline_kpis']['total_confirmed_cases']} cases | "
          f"Hosp Rate={kpis['headline_kpis']['hospitalization_rate_pct']}% | "
          f"Resolved CFR={kpis['headline_kpis']['resolved_case_fatality_rate_pct']}% | "
          f"Positivity={kpis['headline_kpis']['test_positivity_rate_pct']}%")


if __name__ == "__main__":
    main()
