"""
Full Project PDF Report Generator using pure-Python Matplotlib PdfPages.

Reads computed KPIs, data-quality reconciliation logs, and PNG charts from
reports/ and exports a clean, multi-page A4 academic project report to
reports/COVID_19_Disease_Trend_Analysis_Full_Report.pdf.
"""

import json
import textwrap
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import FancyBboxPatch
import pandas as pd
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = PROJECT_ROOT / "reports"
CHARTS_DIR = REPORTS_DIR / "charts"
OUTPUT_PDF = REPORTS_DIR / "COVID_19_Disease_Trend_Analysis_Full_Report.pdf"

A4_SIZE = (8.27, 11.69)
NAVY = "#1D4E89"
DARK_NAVY = "#0F2C59"
TEAL = "#00A896"
SLATE = "#475569"
BORDER = "#CBD5E1"
BG_LIGHT = "#F8FAFC"


def new_page(title_header: str | None = None, page_num: int = 1) -> tuple[plt.Figure, plt.Axes]:
    """Create a blank A4 figure with normalized [0, 1] canvas coordinates."""
    fig = plt.figure(figsize=A4_SIZE, dpi=150)
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    if title_header:
        ax.text(0.06, 0.962, title_header, fontsize=8.5, color=SLATE, fontweight="bold")
        ax.plot([0.06, 0.94], [0.952, 0.952], color=BORDER, linewidth=0.8)
    ax.text(0.06, 0.025, "ANPHSN Disease Surveillance Project (Synthetic Data — Analytics Only)", fontsize=7.5, color=SLATE)
    ax.text(0.94, 0.025, f"Page {page_num}", fontsize=7.5, color=SLATE, ha="right")
    return fig, ax


def draw_section_heading(ax: plt.Axes, y: float, text: str) -> float:
    """Render a styled section heading with bottom accent rule."""
    ax.text(0.06, y, text, fontsize=12.5, fontweight="bold", color=NAVY, va="top")
    ax.plot([0.06, 0.94], [y - 0.018, y - 0.018], color=NAVY, linewidth=1.2)
    return y - 0.032


def draw_wrapped_text(ax: plt.Axes, x: float, y: float, text: str, width: int = 96, fontsize: float = 9.0, color: str = "#1A202C", line_step: float = 0.0165, bold_prefix: str | None = None) -> float:
    """Draw wrapped paragraph text and return updated y position."""
    full_text = f"{bold_prefix}{text}" if bold_prefix else text
    lines = textwrap.wrap(full_text, width=width)
    for idx, line in enumerate(lines):
        ax.text(x, y - idx * line_step, line, fontsize=fontsize, color=color, va="top")
    return y - len(lines) * line_step - 0.006


def draw_table(ax: plt.Axes, y_top: float, headers: list[str], rows: list[list[str]], col_widths: list[float], row_h: float = 0.023, fontsize: float = 7.4) -> float:
    """Render a clean, zebra-striped table on normalized page coordinates."""
    x_start = 0.06
    # Header background
    total_w = sum(col_widths)
    ax.add_patch(FancyBboxPatch((x_start, y_top - row_h), total_w, row_h, boxstyle="square,pad=0", facecolor=NAVY, edgecolor=NAVY))
    cx = x_start
    for h_txt, w in zip(headers, col_widths):
        ax.text(cx + 0.006, y_top - row_h * 0.5, h_txt, fontsize=fontsize, fontweight="bold", color="#FFFFFF", va="center")
        cx += w

    cy = y_top - row_h
    for r_idx, row in enumerate(rows):
        cy -= row_h
        bg = BG_LIGHT if r_idx % 2 == 0 else "#FFFFFF"
        ax.add_patch(FancyBboxPatch((x_start, cy), total_w, row_h, boxstyle="square,pad=0", facecolor=bg, edgecolor="#E2E8F0", linewidth=0.5))
        cx = x_start
        for val, w in zip(row, col_widths):
            max_chars = max(8, int(w * 118))
            txt = str(val)
            if len(txt) > max_chars:
                txt = txt[: max_chars - 2] + ".."
            ax.text(cx + 0.006, cy + row_h * 0.5, txt, fontsize=fontsize, color="#1A202C", va="center")
            cx += w
    return cy - 0.015


def main() -> None:
    """Compile complete PDF report from verified JSON, CSV, and PNG artifacts."""
    with open(REPORTS_DIR / "kpis.json", "r", encoding="utf-8") as f:
        kpis = json.load(f)
    with open(REPORTS_DIR / "data_quality_summary.json", "r", encoding="utf-8") as f:
        dq_sum = json.load(f)

    manifest_df = pd.read_csv(REPORTS_DIR / "injected_issues_manifest.csv")
    dq_log_df = pd.read_csv(REPORTS_DIR / "data_quality_log.csv")
    recon_df = manifest_df.merge(
        dq_log_df[["issue", "source_file", "rows_affected"]],
        on=["issue", "source_file"],
        how="outer",
    )

    h = kpis["headline_kpis"]
    vax = kpis["vaccination_breakdown"]
    age = kpis["age_group_breakdown"]
    reg = kpis["region_breakdown"]
    mdl = kpis["optional_baseline_model"]

    with PdfPages(OUTPUT_PDF) as pdf:
        # ------------------------------------------------------------------
        # PAGE 1: COVER, EXECUTIVE KPI GRID, PROBLEM & OBJECTIVES
        # ------------------------------------------------------------------
        fig, ax = new_page(None, 1)
        ax.add_patch(FancyBboxPatch((0.06, 0.80), 0.88, 0.15, boxstyle="round,pad=0.012", facecolor=DARK_NAVY, edgecolor=DARK_NAVY))
        ax.text(0.08, 0.915, "COVID-19 & Respiratory Disease Trend Analysis", fontsize=17.5, fontweight="bold", color="#FFFFFF")
        ax.text(0.08, 0.882, "End-to-End Healthcare Data Analytics Project Report (ANPHSN Surveillance)", fontsize=10.2, color="#D8E8F8")
        ax.text(0.08, 0.832, f"Window: {kpis['metadata']['date_window']} (24 Months)  |  Stack: Python, Pandas, Oracle SQL, Jupyter, Power BI DAX, Streamlit", fontsize=8.3, color="#CBD5E1")

        # Disclaimer box
        ax.add_patch(FancyBboxPatch((0.06, 0.735), 0.88, 0.048, boxstyle="round,pad=0.006", facecolor="#FFF8E6", edgecolor="#D97706", linewidth=1.0))
        ax.text(0.072, 0.768, "ETHICS & SYNTHETIC DATA NOTICE: All records are 100% synthetic (seed=42) with zero PII. Protected attributes are", fontsize=7.3, fontweight="bold", color="#92400E")
        ax.text(0.072, 0.747, "used solely for fairness monitoring. Findings reflect synthetic statistical patterns only and must NOT be used for medical advice.", fontsize=7.3, color="#92400E")

        # Headline KPI Grid (2 rows x 4 cards)
        y = draw_section_heading(ax, 0.71, "Executive Summary & Headline KPIs")
        cards = [
            ("TOTAL CASES", f"{h['total_confirmed_cases']:,}", f"{h['hospitalized_cases']:,} hospitalized"),
            ("HOSPITALIZATION RATE", f"{h['hospitalization_rate_pct']:.2f}%", f"ICU: {h['icu_rate_among_hospitalized_pct']:.2f}% of hosp"),
            ("RESOLVED CFR", f"{h['resolved_case_fatality_rate_pct']:.2f}%", f"{h['deceased_cases']:,} / {h['resolved_cases']:,} resolved"),
            ("TEST POSITIVITY", f"{h['test_positivity_rate_pct']:.2f}%", f"{h['total_tests_conducted']:,} tests"),
            ("AVG / MEDIAN LOS", f"{h['avg_length_of_stay_days']:.2f} d", f"Median: {h['median_length_of_stay_days']:.1f} d"),
            ("INCIDENCE / 100K", f"{h['incidence_per_100k_population']:.2f}", f"Pop: {h['catchment_population_total']:,}"),
            ("PEAK 7-DAY ROLLING", f"{h['peak_7d_rolling_daily_cases']:.2f}/d", f"{h['peak_7d_rolling_date']}"),
            ("TOP VARIANT SHARE", f"{h['top_variant_share_pct']:.2f}%", f"{h['top_variant_name']}"),
        ]
        cw, ch = 0.208, 0.075
        for idx, (lbl, val, sub) in enumerate(cards):
            r, c = divmod(idx, 4)
            cx = 0.06 + c * (cw + 0.016)
            cy = y - (r + 1) * ch - r * 0.014
            ax.add_patch(FancyBboxPatch((cx, cy), cw, ch, boxstyle="round,pad=0.004", facecolor=BG_LIGHT, edgecolor=BORDER, linewidth=0.8))
            ax.plot([cx, cx + cw], [cy + ch, cy + ch], color=NAVY, linewidth=2.2)
            ax.text(cx + 0.01, cy + ch - 0.018, lbl, fontsize=6.8, fontweight="bold", color=SLATE)
            ax.text(cx + 0.01, cy + ch - 0.044, val, fontsize=11.5, fontweight="bold", color=DARK_NAVY)
            ax.text(cx + 0.01, cy + 0.010, sub, fontsize=6.8, color=SLATE)

        y = y - 2 * ch - 0.036
        y = draw_section_heading(ax, y, "1. Problem Definition, Objectives & Data-Source Decision")
        prob = (
            "Public health networks monitoring co-circulating respiratory diseases such as COVID-19, Influenza-A, and RSV "
            "struggle to distinguish true epidemiological surges from reporting artifacts, fragmented facility logs, and "
            "inconsistent clinical data entry across regions. Without an integrated relational model linking individual case "
            "outcomes to daily testing volumes, variant shifts, and vaccination cohorts, decision-makers cannot accurately "
            "measure hospitalization pressure, Case Fatality Rates, or regional disparities in real time. This project builds "
            "an end-to-end, reproducible analytics pipeline spanning Python ETL, Oracle star-schema SQL, Jupyter, Power BI, and Streamlit."
        )
        y = draw_wrapped_text(ax, 0.06, y, prob, width=102, fontsize=8.5)
        y -= 0.006
        for bullet in [
            "1. Reproducible Pipeline: Generate and clean 24 months of surveillance data with 100% fault-manifest reconciliation.",
            "2. Oracle SQL Star Schema: Model 5 dimensions and 2 fact tables with constraints, views, and 12 multi-pattern queries.",
            "3. Denominator Hygiene: Separate counts, rates, and unresolved active cases (excluding 549 active cases from CFR).",
            "4. Public Dataset Check: Evaluated OWID (CC BY 4.0), JHU CSSE (CC BY 4.0), and CDC Surveillance; selected synthetic relational data for multi-table integrity and controlled anomaly testing.",
        ]:
            y = draw_wrapped_text(ax, 0.07, y, bullet, width=99, fontsize=8.3, line_step=0.015)

        pdf.savefig(fig)
        plt.close(fig)

        # ------------------------------------------------------------------
        # PAGE 2: STAR SCHEMA & DATA QUALITY RECONCILIATION
        # ------------------------------------------------------------------
        fig, ax = new_page("COVID-19 & Respiratory Disease Trend Analysis — Architecture & Data Quality", 2)
        y = draw_section_heading(ax, 0.925, "2. Conformed Star Schema Architecture (Oracle SQL)")
        star_rows = [
            ["DIM_DATE", "Dimension (Calendar)", "793", "date_key", "Role-playing report/onset/outcome/log dates; epi_season"],
            ["DIM_REGION_FACILITY", "Dimension (Geography)", "24", "facility_id", "6 regions, 4 urban/rural tiers, catchment_population, ICU beds"],
            ["DIM_PATHOGEN_VARIANT", "Dimension (Pathogen)", "6", "variant_id", "COVID-19 (JN.1, KP.2, XEC), Influenza-A (H1N1, H3N2), RSV-A/B"],
            ["DIM_PATIENT_COHORT", "Dimension (Cohort)", "45", "cohort_id", "Age group, biological sex, comorbidity tier, risk band"],
            ["DIM_VACCINATION_STATUS", "Dimension (Immunity)", "4", "vax_status_id", "Unvaccinated, Partial, Fully Vaccinated, Boosted"],
            ["FACT_DISEASE_CASES", "Fact (1 row / case)", f"{dq_sum['fact_disease_cases']['cleaned_rows']:,}", "case_id", "Severity, Ct, hospitalization, ICU, LOS, recovery days, cost"],
            ["FACT_DAILY_TESTING", "Fact (1 row / fac-day)", f"{dq_sum['fact_daily_testing']['cleaned_rows']:,}", "testing_log_id", "Tests conducted, positive tests, ICU beds occupied, staff"],
        ]
        y = draw_table(ax, y, ["Table", "Grain / Role", "Rows", "PK", "Key Fields"], star_rows, [0.19, 0.16, 0.06, 0.12, 0.35], row_h=0.022, fontsize=7.1)

        y = draw_section_heading(ax, y - 0.008, "3. Data Quality Audit: Injected Issues vs. Cleaning Log")
        summary_txt = (
            f"Raw Cases: {dq_sum['fact_disease_cases']['original_rows']:,} -> Clean: {dq_sum['fact_disease_cases']['cleaned_rows']:,} "
            f"({dq_sum['fact_disease_cases']['duplicates_removed']} duplicates removed, {dq_sum['fact_disease_cases']['quarantined_orphan_rows']} orphans quarantined). "
            f"Raw Testing: {dq_sum['fact_daily_testing']['original_rows']:,} -> Clean: {dq_sum['fact_daily_testing']['cleaned_rows']:,} "
            f"({dq_sum['fact_daily_testing']['duplicates_removed']} duplicates removed, {dq_sum['fact_daily_testing']['quarantined_orphan_rows']} orphans quarantined)."
        )
        y = draw_wrapped_text(ax, 0.06, y, summary_txt, width=102, fontsize=8.3)

        recon_rows = []
        for _, r in recon_df.iterrows():
            inj = f"{int(r['rows_injected']):,}" if pd.notna(r["rows_injected"]) else "0"
            aff = f"{int(r['rows_affected']):,}" if pd.notna(r["rows_affected"]) else "0"
            recon_rows.append([r["issue"], r["source_file"], inj, aff])
        y = draw_table(
            ax,
            y - 0.004,
            ["Issue / Audit Check", "Source File", "Injected", "Logged"],
            recon_rows,
            [0.42, 0.24, 0.11, 0.11],
            row_h=0.0215,
            fontsize=7.1,
        )
        pdf.savefig(fig)
        plt.close(fig)

        # ------------------------------------------------------------------
        # PAGE 3: SEGMENT TABLES & BASELINE MODEL SUMMARY
        # ------------------------------------------------------------------
        fig, ax = new_page("COVID-19 & Respiratory Disease Trend Analysis — Epidemiological Tables", 3)
        y = draw_section_heading(ax, 0.925, "4. Stratified Epidemiological Outcomes")

        ax.text(0.06, y, "4.1 Outcomes by Vaccination Tier", fontsize=9.8, fontweight="bold", color=DARK_NAVY)
        vax_rows = [
            [t, f"{vax[t]['cases']:,}", f"{vax[t]['hospitalization_rate_pct']:.2f}%", f"{vax[t]['resolved_cfr_pct']:.2f}%", f"{vax[t]['avg_severity']:.2f}"]
            for t in ["Unvaccinated", "Partial", "Fully Vaccinated", "Boosted"]
        ]
        y = draw_table(ax, y - 0.018, ["Vaccination Tier", "Cases", "Hosp Rate", "Resolved CFR", "Avg Severity"], vax_rows, [0.24, 0.14, 0.16, 0.17, 0.17], row_h=0.023, fontsize=7.6)

        ax.text(0.06, y, "4.2 Outcomes & Inpatient Length of Stay (LOS) by Age Group", fontsize=9.8, fontweight="bold", color=DARK_NAVY)
        age_rows = [
            [g, f"{age[g]['cases']:,}", f"{age[g]['hospitalization_rate_pct']:.2f}%", f"{age[g]['resolved_cfr_pct']:.2f}%", f"{age[g]['avg_los_days']:.2f} d", f"{age[g]['median_los_days']:.1f} d"]
            for g in ["0-17", "18-34", "35-49", "50-64", "65+"]
        ]
        y = draw_table(ax, y - 0.018, ["Age Group", "Cases", "Hosp Rate", "Resolved CFR", "Avg LOS", "Median LOS"], age_rows, [0.16, 0.13, 0.15, 0.16, 0.14, 0.14], row_h=0.023, fontsize=7.6)

        ax.text(0.06, y, "4.3 Regional Incidence per 100k Population & Testing Positivity", fontsize=9.8, fontweight="bold", color=DARK_NAVY)
        reg_rows = [
            [rn, f"{rv['cases']:,}", f"{rv['catchment_population']:,}", f"{rv['incidence_per_100k']:.2f}", f"{rv['hospitalization_rate_pct']:.2f}%", f"{rv['test_positivity_rate_pct']:.2f}%"]
            for rn, rv in sorted(reg.items(), key=lambda x: x[1]["incidence_per_100k"], reverse=True)
        ]
        y = draw_table(ax, y - 0.018, ["Region", "Cases", "Population", "Incidence / 100k", "Hosp Rate", "Positivity"], reg_rows, [0.15, 0.12, 0.16, 0.17, 0.14, 0.14], row_h=0.023, fontsize=7.6)

        ax.text(0.06, y, "4.4 Top 3 & Bottom 3 Sentinel Facilities by Test Positivity Rate", fontsize=9.8, fontweight="bold", color=DARK_NAVY)
        fac_rows = []
        for tag, flist in [("Top", kpis["top_5_positivity_facilities"][:3]), ("Bottom", kpis["bottom_5_positivity_facilities"][-3:])]:
            for fac in flist:
                fac_rows.append([tag, fac["facility_name"], fac["region_name"], fac["urban_rural_tier"], f"{int(fac['tests']):,}", f"{fac['positivity_pct']:.2f}%"])
        y = draw_table(ax, y - 0.018, ["Rank", "Facility Name", "Region", "Tier", "Tests", "Positivity"], fac_rows, [0.09, 0.36, 0.11, 0.12, 0.10, 0.10], row_h=0.023, fontsize=7.2)

        y = draw_section_heading(ax, y - 0.004, "5. Optional Baseline Model (Synthetic Associations Only)")
        mdl_txt = (
            f"Balanced Logistic Regression (n_test = {mdl['test_size']:,}, positive rate = {mdl['positive_class_rate_pct']:.2f}%): "
            f"Precision = {mdl['precision']:.4f} | Recall = {mdl['recall']:.4f} | F1 = {mdl['f1_score']:.4f} | "
            f"PR-AUC = {mdl['pr_auc']:.4f} | ROC-AUC = {mdl['roc_auc']:.4f}. Top positive log-odds drivers: "
            f"age_group_65+ (+1.1625), symptom_severity_score (+0.7010), comorbidity_tier_High (3+) (+0.6380), "
            f"vaccination_tier_Unvaccinated (+0.6224). Describes synthetic patterns only; not for individual clinical decisions."
        )
        draw_wrapped_text(ax, 0.06, y, mdl_txt, width=102, fontsize=8.3)
        pdf.savefig(fig)
        plt.close(fig)

        # ------------------------------------------------------------------
        # PAGES 4-6: ALL 7 HIGH-RESOLUTION CHARTS
        # ------------------------------------------------------------------
        chart_pages = [
            [
                ("01_daily_weekly_trend_rolling_avg.png", "Figure 1: 24-Month Daily Reported Cases, 7-Day Rolling Average & Test Positivity (2024–2025)"),
                ("02_pathogen_variant_distribution.png", "Figure 2: Total Confirmed Cases by Pathogen Variant & Monthly Variant Replacement"),
            ],
            [
                ("03_hospitalization_cfr_by_vaccination_age.png", "Figure 3: Hospitalization Rate (%) and Resolved CFR (%) by Vaccination Tier & Age Group"),
                ("04_los_severity_by_outcome.png", "Figure 4: Hospital Length of Stay (Days) by ICU Tier & PCR Viral Load (Ct) Distribution"),
            ],
            [
                ("05_top_bottom_facilities_positivity_los.png", "Figure 5: Top 5 & Bottom 5 Facilities by Positivity Rate and Regional Incidence per 100k"),
                ("06_age_vax_heatmap_and_correlations.png", "Figure 6: Age Group x Vaccination Tier Hospitalization Rate Heatmap & Clinical Correlations"),
            ],
            [
                ("07_optional_baseline_model_associations.png", "Figure 7: Optional Baseline Logistic Regression Associations (Synthetic Data Only)"),
            ],
        ]

        page_idx = 4
        for grp_idx, pair in enumerate(chart_pages):
            fig, ax = new_page("COVID-19 & Respiratory Disease Trend Analysis — Analytical Visualizations", page_idx)
            if grp_idx == 0:
                draw_section_heading(ax, 0.925, "6. Analytical Visualizations (Generated from Cleaned Data)")
                slots = [(0.52, 0.36), (0.09, 0.36)]
            elif len(pair) == 2:
                slots = [(0.54, 0.37), (0.09, 0.37)]
            else:
                slots = [(0.50, 0.40)]

            for (fname, cap), (yb, yh) in zip(pair, slots):
                img = Image.open(CHARTS_DIR / fname)
                img_ax = fig.add_axes([0.07, yb, 0.86, yh])
                img_ax.imshow(img)
                img_ax.axis("off")
                ax.text(0.50, yb - 0.018, cap, fontsize=8.3, color=SLATE, ha="center", style="italic")

            if len(pair) == 1:
                y = draw_section_heading(ax, 0.44, "7. Multi-Platform Deliverables Summary")
                for line in [
                    "Oracle SQL Warehouse (sql/): Oracle 19c/21c+ DDL, SQLcl/SQL*Loader scripts, 4 views, and 12 analytical queries (CTEs, RANK, ROW_NUMBER, LAG, MEDIAN, NULLIF). Note: Local Oracle DB unavailable.",
                    "Jupyter Notebook (notebooks/COVID_19_Disease_Trend_Analysis.ipynb): 16 sections with Markdown explanations before every code cell; executed end-to-end with exit code 0.",
                    "Power BI Blueprint (powerbi/): 3-page layout guide + verified DAX library (measures.dax). Note: Power BI Desktop unavailable locally; no .pbix binary generated.",
                    "Interactive Streamlit App (app/streamlit_app.py): 4 navigation sections, 5 dynamic KPIs, Light/Dark theme toggle button, 6 Plotly charts, 6 filters, CSV export, and empty-filter handling.",
                ]:
                    y = draw_wrapped_text(ax, 0.06, y, line, width=100, fontsize=8.2, line_step=0.015)

            pdf.savefig(fig)
            plt.close(fig)
            page_idx += 1

        # ------------------------------------------------------------------
        # FINAL PAGE: KEY FINDINGS, RECOMMENDATIONS & LIMITATIONS
        # ------------------------------------------------------------------
        fig, ax = new_page("COVID-19 & Respiratory Disease Trend Analysis — Insights & Recommendations", page_idx)
        y = draw_section_heading(ax, 0.925, "8. Key Data-Driven Findings (Computed from Cleaned Data)")
        findings = [
            "1. Winter Respiratory Surges: Volume jumped +104.33% MoM in Dec 2024 to peak in Jan 2025 (1,328 cases; 48.29 peak 7-day rolling average on 2025-01-11), with renewed Dec 2025 growth (+22.38% MoM).",
            "2. Vaccination Protection Gap: Unvaccinated cases had 23.25% hospitalization and 3.03% resolved CFR compared to 10.65% hospitalization and 1.00% CFR for Boosted cases (10.00% / 0.99% for Fully Vaccinated).",
            "3. Age Escalation: Patients aged 65+ experienced 30.56% hospitalization, 4.83% resolved CFR, and 9.41 days mean LOS (median 9.0 d), versus 4.69% hospitalization and 0.28% CFR in ages 18-34.",
            "4. Geographic Incidence Disparity: Coastal (362.62/100k) and North (346.67/100k) carried ~60% higher population-normalized incidence than Central (215.93/100k).",
            "5. Variant Replacement: COVID-19 - Omicron XEC accounted for 4,233 cases (28.33% share) across the 24-month window.",
        ]
        for ftxt in findings:
            y = draw_wrapped_text(ax, 0.06, y, ftxt, width=100, fontsize=8.4, line_step=0.0155)

        y = draw_section_heading(ax, y - 0.012, "9. Public Health & Operational Recommendations")
        recs = [
            "1. Stage Pre-Winter ICU Buffers: Activate surge capacity protocols by late November whenever 7-day rolling cases exceed 30/day or MoM growth exceeds +35%.",
            "2. Prioritize Senior & Unvaccinated Outreach: Focus booster clinics on 65+ and 50-64 cohorts with High (3+) comorbidities.",
            "3. Allocate Supplies by Incidence per 100k: Weight diagnostic reagent shipments toward Coastal and North rather than raw volume alone.",
            "4. Enforce Portal-Level Input Validation: Reject non-ISO dates (218 fixed), invalid channel codes (255 fixed), and negative LOS (44 fixed) at submission.",
            "5. Automate Quarantine & Active-Case Audits: Route orphan FKs (60 cases, 25 testing logs) and >21-day active cases for weekly steward closure.",
        ]
        for rtxt in recs:
            y = draw_wrapped_text(ax, 0.06, y, rtxt, width=100, fontsize=8.4, line_step=0.0155)

        y = draw_section_heading(ax, y - 0.012, "10. Limitations & Conclusion")
        lim_txt = (
            "Limitations: (1) Synthetic probabilistic data reflecting programmed drivers rather than real clinical trials; "
            "(2) 45-cohort demographic abstraction preventing patient-level longitudinal tracking; (3) batch CSV ingestion without "
            "live Oracle/Power BI runtimes in the local sandbox. Conclusion: This project delivers a complete, reproducible, "
            "ethically governed healthcare analytics solution uniting Python, Oracle SQL, Jupyter, Power BI DAX, and Streamlit."
        )
        draw_wrapped_text(ax, 0.06, y, lim_txt, width=100, fontsize=8.5, line_step=0.016)

        pdf.savefig(fig)
        plt.close(fig)

    size_kb = OUTPUT_PDF.stat().st_size / 1024.0
    print(f"PDF report generated successfully: {OUTPUT_PDF} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
