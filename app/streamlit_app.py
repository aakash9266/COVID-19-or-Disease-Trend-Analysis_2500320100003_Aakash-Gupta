"""
Interactive Streamlit Dashboard for COVID-19 & Respiratory Disease Trend Analysis.

Reads cleaned star-schema CSV tables from data/clean/ via relative paths,
supports dynamic sidebar filtering across 6 dimensions, displays 4+ KPI cards,
6 interactive Plotly visualizations, dynamic computed insights, CSV download,
and graceful empty-filter handling.
"""

from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ==============================================================================
# PAGE CONFIG & RELATIVE PATHS
# ==============================================================================
st.set_page_config(
    page_title="ANPHSN Disease Trend Analytics",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ==============================================================================
# LIGHT / DARK THEME STATE & STYLING
# ==============================================================================
if "theme_mode" not in st.session_state:
    st.session_state["theme_mode"] = "light"


def toggle_theme() -> None:
    """Toggle UI and chart theme between light and dark modes."""
    st.session_state["theme_mode"] = "dark" if st.session_state["theme_mode"] == "light" else "light"


is_dark = st.session_state["theme_mode"] == "dark"
plotly_template = "plotly_dark" if is_dark else "plotly_white"


def style_theme_css(dark: bool) -> None:
    """Inject consistent CSS variables and surface styling for light/dark themes."""
    if dark:
        css = """
        <style>
        .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
            background-color: #0E1117 !important;
            color: #F1F5F9 !important;
        }
        [data-testid="stHeader"] {
            background-color: rgba(14, 17, 23, 0.92) !important;
            color: #F1F5F9 !important;
        }
        [data-testid="stSidebar"] {
            background-color: #161B22 !important;
            border-right: 1px solid #2D3748 !important;
        }
        [data-testid="stSidebar"] * {
            color: #E2E8F0 !important;
        }
        [data-testid="stMetric"] {
            background-color: #161B22 !important;
            border: 1px solid #2D3748 !important;
            border-top: 3px solid #38BDF8 !important;
            border-radius: 8px !important;
            padding: 12px 14px !important;
        }
        [data-testid="stMetricLabel"] p, [data-testid="stCaptionContainer"] p {
            color: #94A3B8 !important;
        }
        [data-testid="stMetricValue"] {
            color: #F8FAFC !important;
        }
        h1, h2, h3, h4, p, li, label, .stMarkdown {
            color: #F1F5F9 !important;
        }
        .stButton > button, .stDownloadButton > button {
            background-color: #1E293B !important;
            color: #F8FAFC !important;
            border: 1px solid #38BDF8 !important;
            border-radius: 6px !important;
        }
        .stButton > button:hover, .stDownloadButton > button:hover {
            background-color: #1D4E89 !important;
            border-color: #7DD3FC !important;
        }
        [data-baseweb="select"] > div, [data-baseweb="input"] > div {
            background-color: #0E1117 !important;
            border-color: #334155 !important;
            color: #F1F5F9 !important;
        }
        </style>
        """
    else:
        css = """
        <style>
        .stApp, [data-testid="stAppViewContainer"] {
            background-color: #F8FAFC !important;
            color: #1A202C !important;
        }
        [data-testid="stMetric"] {
            background-color: #FFFFFF !important;
            border: 1px solid #CBD5E1 !important;
            border-top: 3px solid #1D4E89 !important;
            border-radius: 8px !important;
            padding: 12px 14px !important;
        }
        .stButton > button {
            border-radius: 6px !important;
            border: 1px solid #1D4E89 !important;
        }
        </style>
        """
    st.markdown(css, unsafe_allow_html=True)


def apply_chart_theme(fig: go.Figure) -> go.Figure:
    """Apply active light or dark layout colors cleanly to Plotly figures."""
    fig.update_layout(
        template=plotly_template,
        paper_bgcolor="#161B22" if is_dark else "#FFFFFF",
        plot_bgcolor="#0E1117" if is_dark else "#FFFFFF",
        font_color="#E2E8F0" if is_dark else "#1A202C",
    )
    return fig


style_theme_css(is_dark)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"


def safe_pct(numerator: float, denominator: float) -> float | None:
    """Safely calculate percentage without zero division."""
    if denominator is None or denominator == 0 or pd.isna(denominator):
        return None
    return float((numerator / denominator) * 100.0)


@st.cache_data
def load_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load cleaned star-schema CSVs from data/clean/ using relative paths."""
    dim_date = pd.read_csv(CLEAN_DIR / "dim_date.csv", keep_default_na=False)
    dim_fac = pd.read_csv(CLEAN_DIR / "dim_region_facility.csv", keep_default_na=False)
    dim_var = pd.read_csv(CLEAN_DIR / "dim_pathogen_variant.csv", keep_default_na=False)
    dim_coh = pd.read_csv(CLEAN_DIR / "dim_patient_cohort.csv", keep_default_na=False)
    dim_vax = pd.read_csv(CLEAN_DIR / "dim_vaccination_status.csv", keep_default_na=False)

    cases = pd.read_csv(
        CLEAN_DIR / "fact_disease_cases.csv",
        parse_dates=["report_date", "onset_date", "outcome_date"],
    )
    testing = pd.read_csv(CLEAN_DIR / "fact_daily_testing.csv", parse_dates=["log_date"])

    cases_enriched = (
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
    cases_enriched["year_month"] = cases_enriched["report_date"].dt.to_period("M").astype(str)

    testing_enriched = testing.merge(dim_fac, on="facility_id", how="left").merge(dim_var, on="variant_id", how="left")
    testing_enriched["year_month"] = testing_enriched["log_date"].dt.to_period("M").astype(str)
    return cases_enriched, testing_enriched, dim_fac


cases_df, testing_df, dim_fac_df = load_data()

# ==============================================================================
# SIDEBAR NAVIGATION & FILTERS
# ==============================================================================
st.sidebar.title("🩺 ANPHSN Surveillance")
section = st.sidebar.radio(
    "Navigation",
    ["Overview", "Epidemiological Analysis", "Insights & Capacity", "Data Explorer"],
)

st.sidebar.markdown("---")
st.sidebar.subheader("Global Filters")

min_date = cases_df["report_date"].min().date()
max_date = cases_df["report_date"].max().date()
date_range = st.sidebar.date_input(
    "Report Date Range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)

# Handle single-date intermediate selection cleanly
if isinstance(date_range, (list, tuple)) and len(date_range) == 2:
    start_dt, end_dt = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
else:
    start_dt = end_dt = pd.Timestamp(date_range[0] if isinstance(date_range, (list, tuple)) else date_range)

all_regions = sorted(cases_df["region_name"].dropna().unique().tolist())
sel_regions = st.sidebar.multiselect("Region", all_regions, default=all_regions)

all_diseases = sorted(cases_df["disease_name"].dropna().unique().tolist())
sel_diseases = st.sidebar.multiselect("Disease", all_diseases, default=all_diseases)

all_ages = ["0-17", "18-34", "35-49", "50-64", "65+"]
sel_ages = st.sidebar.multiselect("Age Group", all_ages, default=all_ages)

all_vax = ["Unvaccinated", "Partial", "Fully Vaccinated", "Boosted"]
sel_vax = st.sidebar.multiselect("Vaccination Tier", all_vax, default=all_vax)

all_tiers = ["Metro", "Urban", "Semi-Urban", "Rural"]
sel_tiers = st.sidebar.multiselect("Urban / Rural Tier", all_tiers, default=all_tiers)

# Apply filters dynamically
f_cases = cases_df[
    (cases_df["report_date"] >= start_dt)
    & (cases_df["report_date"] <= end_dt)
    & (cases_df["region_name"].isin(sel_regions))
    & (cases_df["disease_name"].isin(sel_diseases))
    & (cases_df["age_group"].isin(sel_ages))
    & (cases_df["vaccination_tier"].isin(sel_vax))
    & (cases_df["urban_rural_tier"].isin(sel_tiers))
].copy()

f_testing = testing_df[
    (testing_df["log_date"] >= start_dt)
    & (testing_df["log_date"] <= end_dt)
    & (testing_df["region_name"].isin(sel_regions))
    & (testing_df["disease_name"].isin(sel_diseases))
    & (testing_df["urban_rural_tier"].isin(sel_tiers))
].copy()

# Header & Theme Toggle Button
h_col1, h_col2 = st.columns([5.5, 1.4])
with h_col1:
    st.title("COVID-19 & Respiratory Disease Trend Surveillance")
with h_col2:
    st.write("")
    btn_label = "☀️ Light Mode" if is_dark else "🌙 Dark Mode"
    st.button(btn_label, on_click=toggle_theme, key="header_theme_toggle", width="stretch")

st.caption(
    "Data Source: **Aegis National Public Health Surveillance Network (ANPHSN)** — "
    "**Synthetic Surveillance Dataset (2024–2025)** generated for academic analytics. "
    "Outputs describe statistical patterns in synthetic data only and do not constitute medical advice."
)

# Graceful empty filter handling
if f_cases.empty:
    st.warning("No surveillance records match the selected filter combination. Please widen one or more sidebar filters.")
    st.stop()

# ==============================================================================
# COMPUTED KPIs FROM FILTERED DATA
# ==============================================================================
total_cases = int(len(f_cases))
hosp_cases = int(f_cases["is_hospitalized"].sum())
hosp_rate = safe_pct(hosp_cases, total_cases)

resolved = f_cases[f_cases["case_status"].isin(["Recovered", "Deceased"])]
deceased_cases = int((resolved["case_status"] == "Deceased").sum())
resolved_cfr = safe_pct(deceased_cases, len(resolved))

icu_cases = int(f_cases["is_icu_admitted"].sum())
icu_among_hosp = safe_pct(icu_cases, hosp_cases)

los_valid = f_cases["length_of_stay_days"].dropna()
avg_los = float(los_valid.mean()) if not los_valid.empty else None
med_los = float(los_valid.median()) if not los_valid.empty else None

tot_tests = int(f_testing["tests_conducted"].dropna().sum()) if not f_testing.empty else 0
tot_pos = int(f_testing["positive_tests"].dropna().sum()) if not f_testing.empty else 0
pos_rate = safe_pct(tot_pos, tot_tests)

active_facs = dim_fac_df[
    dim_fac_df["region_name"].isin(sel_regions) & dim_fac_df["urban_rural_tier"].isin(sel_tiers)
]
pop_sum = int(active_facs["catchment_population"].sum())
inc_100k = (total_cases / pop_sum * 100000.0) if pop_sum > 0 else None

# Top KPI Row
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Total Confirmed Cases", f"{total_cases:,}", f"{hosp_cases:,} hospitalized")
k2.metric("Hospitalization Rate", f"{hosp_rate:.2f}%" if hosp_rate is not None else "N/A")
k3.metric("Resolved CFR", f"{resolved_cfr:.2f}%" if resolved_cfr is not None else "N/A", f"{deceased_cases:,} / {len(resolved):,} resolved")
k4.metric("Test Positivity Rate", f"{pos_rate:.2f}%" if pos_rate is not None else "N/A", f"{tot_tests:,} tests")
k5.metric("Avg / Median LOS", f"{avg_los:.1f}d / {med_los:.0f}d" if avg_los is not None else "N/A", f"ICU: {icu_among_hosp:.1f}% of hosp" if icu_among_hosp else "ICU: N/A")

st.markdown("---")

# ==============================================================================
# SECTION 1: OVERVIEW
# ==============================================================================
if section == "Overview":
    st.subheader("Epidemic Trajectory & Pathogen Breakdown")

    daily = f_cases.groupby("report_date").size().rename("daily_cases").reset_index().sort_values("report_date")
    daily["rolling_7d"] = daily["daily_cases"].rolling(7, min_periods=1).mean()

    fig_trend = go.Figure()
    fig_trend.add_trace(
        go.Bar(x=daily["report_date"], y=daily["daily_cases"], name="Daily Cases", marker_color="rgba(29, 78, 137, 0.30)")
    )
    fig_trend.add_trace(
        go.Scatter(x=daily["report_date"], y=daily["rolling_7d"], name="7-Day Rolling Avg", line=dict(color="#1D4E89", width=2.5))
    )
    fig_trend.update_layout(
        title="Daily Reported Cases & 7-Day Rolling Average",
        xaxis_title="Report Date",
        yaxis_title="Confirmed Cases",
        hovermode="x unified",
        height=390,
    )
    st.plotly_chart(apply_chart_theme(fig_trend), width="stretch")

    c1, c2 = st.columns(2)
    with c1:
        var_grp = f_cases.groupby(["year_month", "variant_name"]).size().reset_index(name="cases")
        fig_var = px.bar(
            var_grp,
            x="year_month",
            y="cases",
            color="variant_name",
            title="Monthly Variant Circulation Mix",
            labels={"year_month": "Month", "cases": "Confirmed Cases", "variant_name": "Variant"},
        )
        fig_var.update_layout(height=360)
        st.plotly_chart(apply_chart_theme(fig_var), width="stretch")

    with c2:
        st_grp = f_cases["case_status"].value_counts().reset_index()
        st_grp.columns = ["case_status", "cases"]
        fig_status = px.pie(
            st_grp,
            names="case_status",
            values="cases",
            hole=0.45,
            title="Case Lifecycle Status Share",
            color_discrete_sequence=px.colors.qualitative.Set2,
        )
        fig_status.update_layout(height=360)
        st.plotly_chart(apply_chart_theme(fig_status), width="stretch")

# ==============================================================================
# SECTION 2: EPIDEMIOLOGICAL ANALYSIS
# ==============================================================================
elif section == "Epidemiological Analysis":
    st.subheader("Risk Stratification, Vaccination Impact & Clinical Distributions")

    c1, c2 = st.columns(2)
    with c1:
        vax_rows = []
        for tier in [v for v in all_vax if v in f_cases["vaccination_tier"].unique()]:
            sub = f_cases[f_cases["vaccination_tier"] == tier]
            res_sub = sub[sub["case_status"].isin(["Recovered", "Deceased"])]
            vax_rows.append(
                {
                    "Vaccination Tier": tier,
                    "Hospitalization Rate (%)": safe_pct(sub["is_hospitalized"].sum(), len(sub)) or 0.0,
                    "Resolved CFR (%)": safe_pct((res_sub["case_status"] == "Deceased").sum(), len(res_sub)) or 0.0,
                }
            )
        vax_chart_df = pd.DataFrame(vax_rows).melt(id_vars="Vaccination Tier", var_name="Metric", value_name="Rate (%)")
        fig_vax = px.bar(
            vax_chart_df,
            x="Vaccination Tier",
            y="Rate (%)",
            color="Metric",
            barmode="group",
            title="Hospitalization Rate & Resolved CFR by Vaccination Tier",
            color_discrete_map={"Hospitalization Rate (%)": "#1D4E89", "Resolved CFR (%)": "#D62828"},
        )
        fig_vax.update_layout(height=380)
        st.plotly_chart(apply_chart_theme(fig_vax), width="stretch")

    with c2:
        heat_df = (
            f_cases.pivot_table(index="age_group", columns="vaccination_tier", values="is_hospitalized", aggfunc="mean")
            * 100.0
        )
        ordered_idx = [a for a in all_ages if a in heat_df.index]
        ordered_cols = [v for v in all_vax if v in heat_df.columns]
        heat_df = heat_df.reindex(index=ordered_idx, columns=ordered_cols)
        fig_heat = px.imshow(
            heat_df.round(1),
            text_auto=True,
            color_continuous_scale="YlOrRd",
            title="Hospitalization Rate (%) Matrix: Age Group × Vaccination Tier",
            labels={"x": "Vaccination Tier", "y": "Age Group", "color": "Hosp Rate (%)"},
        )
        fig_heat.update_layout(height=380)
        st.plotly_chart(apply_chart_theme(fig_heat), width="stretch")

    c3, c4 = st.columns(2)
    with c3:
        los_df = f_cases[f_cases["length_of_stay_days"].notna()].copy()
        if not los_df.empty:
            los_df["Care Tier"] = np.where(los_df["is_icu_admitted"] == 1, "ICU Admitted", "General Ward")
            fig_los = px.box(
                los_df,
                x="Care Tier",
                y="length_of_stay_days",
                color="Care Tier",
                title="Hospital Length of Stay (Days) by Care Tier",
                labels={"length_of_stay_days": "Length of Stay (Days)"},
                color_discrete_map={"General Ward": "#00A896", "ICU Admitted": "#D62828"},
            )
            fig_los.update_layout(height=360, showlegend=False)
            st.plotly_chart(apply_chart_theme(fig_los), width="stretch")
        else:
            st.info("No hospitalized Length of Stay records available for the current filter selection.")

    with c4:
        ct_df = f_cases[f_cases["viral_load_ct"].notna()].copy()
        if not ct_df.empty:
            ct_df["Outcome"] = np.where(ct_df["is_hospitalized"] == 1, "Hospitalized", "Outpatient")
            fig_ct = px.histogram(
                ct_df,
                x="viral_load_ct",
                color="Outcome",
                nbins=30,
                barmode="overlay",
                opacity=0.65,
                title="PCR Viral Load (Ct) Distribution by Hospitalization",
                labels={"viral_load_ct": "Viral Load Ct (Lower = Higher Viral Load)"},
                color_discrete_map={"Outpatient": "#00A896", "Hospitalized": "#D62828"},
            )
            fig_ct.update_layout(height=360)
            st.plotly_chart(apply_chart_theme(fig_ct), width="stretch")
        else:
            st.info("No non-null Viral Load Ct measurements in the filtered selection.")

# ==============================================================================
# SECTION 3: INSIGHTS & CAPACITY
# ==============================================================================
elif section == "Insights & Capacity":
    st.subheader("Dynamic Key Insights & Healthcare Capacity")

    # Compute insights dynamically from filtered subset
    top_var_series = f_cases["variant_name"].value_counts()
    top_var_name = top_var_series.index[0]
    top_var_pct = safe_pct(top_var_series.iloc[0], total_cases) or 0.0

    reg_counts = f_cases.groupby("region_name").size().reset_index(name="cases")
    reg_pop = active_facs.groupby("region_name")["catchment_population"].sum().reset_index()
    reg_merged = reg_counts.merge(reg_pop, on="region_name", how="left")
    reg_merged["inc_100k"] = np.where(reg_merged["catchment_population"] > 0, reg_merged["cases"] / reg_merged["catchment_population"] * 100000.0, 0.0)
    top_reg_row = reg_merged.sort_values("inc_100k", ascending=False).iloc[0]

    unvax_sub = f_cases[f_cases["vaccination_tier"] == "Unvaccinated"]
    boost_sub = f_cases[f_cases["vaccination_tier"] == "Boosted"]
    unvax_hosp = safe_pct(unvax_sub["is_hospitalized"].sum(), len(unvax_sub)) if not unvax_sub.empty else None
    boost_hosp = safe_pct(boost_sub["is_hospitalized"].sum(), len(boost_sub)) if not boost_sub.empty else None

    senior_sub = f_cases[f_cases["age_group"] == "65+"]
    senior_hosp = safe_pct(senior_sub["is_hospitalized"].sum(), len(senior_sub)) if not senior_sub.empty else None

    st.markdown(
        f"""
        **Key Findings Computed Dynamically from Current Selection (`{total_cases:,}` cases):**
        - **Dominant Strain**: **{top_var_name}** accounts for **{top_var_pct:.1f}%** ({top_var_series.iloc[0]:,} cases) of filtered infections.
        - **Regional Burden**: **{top_reg_row['region_name']}** shows the highest incidence at **{top_reg_row['inc_100k']:.1f} cases per 100,000 residents** ({int(top_reg_row['cases']):,} cases).
        - **Vaccination Protection Gap**: {"Unvaccinated cases show a **" + f"{unvax_hosp:.1f}%** hospitalization rate compared to **" + f"{boost_hosp:.1f}%** among Boosted cases." if (unvax_hosp is not None and boost_hosp is not None) else "Select both Unvaccinated and Boosted tiers to compare protection gaps."}
        - **Age Vulnerability**: {"Patients aged **65+** exhibit a **" + f"{senior_hosp:.1f}%** hospitalization rate in the current filter window." if senior_hosp is not None else "Age 65+ cohort is currently filtered out."}
        - **Overall Population Incidence**: **{f'{inc_100k:.1f}' if inc_100k is not None else 'N/A'} cases per 100k** across {len(active_facs)} active sentinel facilities.
        """
    )

    c1, c2 = st.columns(2)
    with c1:
        fig_reg = px.bar(
            reg_merged.sort_values("inc_100k", ascending=True),
            x="inc_100k",
            y="region_name",
            orientation="h",
            title="Incidence Rate per 100,000 Population by Region",
            labels={"inc_100k": "Cases per 100k Residents", "region_name": "Region"},
            color_discrete_sequence=["#1D4E89"],
        )
        fig_reg.update_layout(height=360)
        st.plotly_chart(apply_chart_theme(fig_reg), width="stretch")

    with c2:
        if not f_testing.empty:
            fac_cap = (
                f_testing.groupby(["facility_name", "icu_bed_capacity"])
                .agg(
                    avg_icu_occ=("icu_beds_occupied", "mean"),
                    tests=("tests_conducted", "sum"),
                    positives=("positive_tests", "sum"),
                )
                .reset_index()
            )
            fac_cap["icu_occ_pct"] = (fac_cap["avg_icu_occ"] / fac_cap["icu_bed_capacity"]) * 100.0
            fac_cap["positivity_pct"] = np.where(fac_cap["tests"] > 0, (fac_cap["positives"] / fac_cap["tests"]) * 100.0, 0.0)
            fig_cap = px.scatter(
                fac_cap,
                x="positivity_pct",
                y="icu_occ_pct",
                size="tests",
                hover_name="facility_name",
                title="Facility Test Positivity (%) vs. Average ICU Occupancy (%)",
                labels={"positivity_pct": "Test Positivity (%)", "icu_occ_pct": "Avg ICU Bed Occupancy (%)"},
                color_discrete_sequence=["#F77F00"],
            )
            fig_cap.update_layout(height=360)
            st.plotly_chart(apply_chart_theme(fig_cap), width="stretch")
        else:
            st.info("No testing capacity logs match the current filter criteria.")

# ==============================================================================
# SECTION 4: DATA EXPLORER
# ==============================================================================
else:
    st.subheader("Filtered Surveillance Records & Export")
    display_cols = [
        "case_id",
        "report_date",
        "region_name",
        "facility_name",
        "urban_rural_tier",
        "disease_name",
        "variant_name",
        "age_group",
        "comorbidity_tier",
        "vaccination_tier",
        "transmission_channel",
        "case_status",
        "symptom_severity_score",
        "viral_load_ct",
        "is_hospitalized",
        "is_icu_admitted",
        "length_of_stay_days",
        "recovery_days",
        "treatment_cost_usd",
    ]
    st.dataframe(f_cases[display_cols].head(500), width="stretch", height=440)
    st.caption(f"Showing first {min(500, total_cases):,} of {total_cases:,} filtered records. Download full filtered dataset below.")
    csv_bytes = f_cases[display_cols].to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download Filtered Surveillance CSV",
        data=csv_bytes,
        file_name="filtered_disease_surveillance_cases.csv",
        mime="text/csv",
    )
