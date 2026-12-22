
import os
import streamlit as st
import requests
import pandas as pd
import plotly.express as px

# Company and supplementary demo API configuration
COMPANY_API_URL = os.getenv(
    "COMPANY_API_URL",
    "http://127.0.0.1:8010"
)

DEMO_API_URL = os.getenv(
    "DEMO_API_URL",
    "http://127.0.0.1:8011"
)

st.set_page_config(
    page_title="CarbonTrack AI",
    page_icon="\U0001F331",
    layout="wide"
)

# ---------------- PAGE HEADER ----------------

st.title("CarbonTrack AI")
st.subheader("Carbon Emissions Reporting Platform")

st.write(
    "Monitor reported emissions, explore emission sources "
    "and analyse available reporting periods."
)

# ---------------- API CONNECTION ----------------

def get_api_data(base_url, endpoint):
    response = requests.get(
        f"{base_url}{endpoint}",
        timeout=15
    )
    response.raise_for_status()
    return response.json()


try:
    # Primary source: company-provided dataset on port 8010.
    health = get_api_data(COMPANY_API_URL, "/health")
    summary = get_api_data(COMPANY_API_URL, "/api/summary")
    hotspots = get_api_data(
        COMPANY_API_URL,
        "/api/analytics/hotspots?limit=50"
    )
    monthly = get_api_data(
        COMPANY_API_URL,
        "/api/analytics/monthly-trend"
    )
    factor_validity = get_api_data(
        COMPANY_API_URL,
        "/api/analytics/factor-validity-status"
    )

    # Supplementary source: clearly labelled illustrative demo data on port 8011.
    intensity = get_api_data(
        DEMO_API_URL,
        "/api/analytics/emission-intensity"
    )
    yoy = get_api_data(
        DEMO_API_URL,
        "/api/analytics/year-over-year"
    )

    st.success("Backend connected successfully")

except requests.RequestException as error:
    st.error(f"Backend API connection failed: {error}")
    st.stop()


# ---------------- EMISSION SUBMISSION FORMS ----------------

st.divider()
st.header("Submit Emission Activity")

st.write(
    "Submit new Scope 1 or Scope 2 activity data. "
    "The backend will check the applicable emission factor."
)


def render_submission_form(scope, endpoint):

    with st.form(key=f"{scope}_submission_form"):

        st.subheader(f"{scope} Activity")

        activity_name = st.text_input(
            "Activity Name",
            placeholder="Example: Diesel"
        )

        quantity = st.number_input(
            "Activity Quantity",
            min_value=0.000001,
            value=1.0,
            step=1.0
        )

        activity_unit = st.text_input(
            "Activity Unit",
            placeholder="Example: litre, kWh, kg"
        )

        activity_date = st.date_input(
            "Activity Date"
        )

        period_label = st.text_input(
            "Reporting Period",
            placeholder="Example: December 2026"
        )

        location = st.text_input(
            "Location",
            placeholder="Example: Factory A"
        )

        submitted = st.form_submit_button(
            f"Submit {scope} Activity",
            type="primary"
        )

        if submitted:

            if not activity_name.strip():
                st.error("Please enter an activity name.")

            elif not activity_unit.strip():
                st.error("Please enter an activity unit.")

            else:

                payload = {
                    "activity_name": activity_name.strip(),
                    "quantity": quantity,
                    "activity_unit": activity_unit.strip(),
                    "activity_date": str(activity_date),
                    "period_label": period_label.strip() or None,
                    "location": location.strip() or None,
                    "actor": "frontend_user"
                }

                try:
                    response = requests.post(
                        f"{COMPANY_API_URL}{endpoint}",
                        json=payload,
                        timeout=15
                    )

                    if response.status_code == 201:

                        result = response.json()

                        st.success(
                            result["message"]
                        )

                        st.write(
                            f"**Record ID:** {result['record_id']}"
                        )

                        st.write(
                            f"**Factor Status:** {result['factor_status']}"
                        )

                        st.write(
                            f"**Record Status:** {result['record_status']}"
                        )

                        if result["record_status"] == "pending_review":

                            st.warning(
                                "Emission factor is unavailable or its "
                                "validity is unknown. This submission "
                                "has been saved for review. No emissions "
                                "value has been calculated."
                            )

                        elif result["calculated_emissions_tco2"] is not None:

                            st.metric(
                                "Calculated Emissions (tCO2)",
                                f"{result['calculated_emissions_tco2']:.6f}"
                            )

                    else:
                        st.error(
                            f"Submission failed ({response.status_code}): "
                            f"{response.text}"
                        )

                except requests.RequestException as error:
                    st.error(
                        f"Could not connect to submission API: {error}"
                    )


scope1_tab, scope2_tab = st.tabs(
    ["Scope 1 Submission", "Scope 2 Submission"]
)

with scope1_tab:
    render_submission_form(
        "Scope 1",
        "/api/emissions/scope-1"
    )

with scope2_tab:
    render_submission_form(
        "Scope 2",
        "/api/emissions/scope-2"
    )

# ---------------- BUSINESS METRICS FORM ----------------

st.divider()
st.header("Business Metrics Submission")

st.write(
    "Submit business output or operational metrics. "
    "These records can support future emission-intensity analysis "
    "after their units and reporting periods are validated."
)

with st.form(key="business_metrics_form"):

    metric_name = st.text_input(
        "Metric Name",
        placeholder="Example: Production Output"
    )

    metric_value = st.number_input(
        "Metric Value",
        min_value=0.0,
        value=0.0,
        step=1.0
    )

    metric_unit = st.text_input(
        "Metric Unit",
        placeholder="Example: tonnes, units, INR"
    )

    period_label = st.text_input(
        "Reporting Period",
        placeholder="Example: December 2026"
    )

    metric_date = st.date_input(
        "Metric Date"
    )

    location = st.text_input(
        "Location",
        placeholder="Example: Factory A"
    )

    submitted = st.form_submit_button(
        "Submit Business Metric",
        type="primary"
    )

    if submitted:

        if not metric_name.strip():
            st.error("Please enter a metric name.")

        elif not metric_unit.strip():
            st.error("Please enter a metric unit.")

        elif not period_label.strip():
            st.error("Please enter the reporting period.")

        else:

            payload = {
                "metric_name": metric_name.strip(),
                "metric_value": metric_value,
                "metric_unit": metric_unit.strip(),
                "period_label": period_label.strip(),
                "metric_date": str(metric_date),
                "location": location.strip() or None,
                "actor": "frontend_user"
            }

            try:
                response = requests.post(
                    f"{COMPANY_API_URL}/api/business-metrics",
                    json=payload,
                    timeout=15
                )

                if response.status_code in (200, 201):

                    result = response.json()

                    st.success(result["message"])

                    st.write(
                        f"**Metric ID:** {result['metric_id']}"
                    )

                    st.write(
                        f"**Metric Name:** {result['metric_name']}"
                    )

                    st.info(
                        "Business metric saved. Its suitability for "
                        "emission-intensity calculations still requires "
                        "validation against emissions and reporting periods."
                    )

                else:
                    st.error(
                        f"Submission failed ({response.status_code}): "
                        f"{response.text}"
                    )

            except requests.RequestException as error:
                st.error(
                    f"Could not connect to Business Metrics API: {error}"
                )



# ---------------- KPI CARDS ----------------

st.header("Emissions Overview")
st.info(
    "Primary dashboard data: company-provided GHG Sheet.xlsx records. "
    "Supplementary demo calculations are shown separately and labelled."
)

scope_data = {
    item["scope"]: item
    for item in summary["scope_summary"]
}

col1, col2, col3, col4 = st.columns(4)

col1.metric("Total Records", summary["total_records"])

col2.metric(
    "Scope 1 Records",
    scope_data.get("Scope 1", {}).get("records", 0)
)

col3.metric(
    "Scope 2 Records",
    scope_data.get("Scope 2", {}).get("records", 0)
)

col4.metric(
    "Scope 3 Records",
    scope_data.get("Scope 3", {}).get("records", 0)
)

st.info(summary["note"])

st.divider()


# ---------------- CHART 1: SCOPE-WISE EMISSIONS ----------------

st.header("1. Scope-wise Emissions")

scope_df = pd.DataFrame(summary["scope_summary"])

if not scope_df.empty:
    fig_scope = px.bar(
        scope_df,
        x="scope",
        y="reported_emissions_tco2",
        color="scope",
        title="Source-reported Emissions by Scope",
        labels={
            "scope": "Emission Scope",
            "reported_emissions_tco2": "Reported Emissions (tCOâ‚‚)"
        },
        text_auto=".3s"
    )

    fig_scope.update_layout(showlegend=False)

    st.plotly_chart(
        fig_scope,
        width="stretch"
    )

st.caption(
    "This is a scope-wise comparison, not a year-over-year comparison. "
    "Calendar-year data is insufficient for a valid YoY chart."
)


# ---------------- CHART 2: HOTSPOT DONUT ----------------

st.divider()
st.header("2. Emission Source Distribution")

hotspot_df = pd.DataFrame(hotspots["hotspots"])

if not hotspot_df.empty:

    hotspot_df["source_label"] = (
        hotspot_df["scope"] + " - " + hotspot_df["activity_name"]
    )

    fig_donut = px.pie(
        hotspot_df,
        names="source_label",
        values="reported_emissions_tco2",
        hole=0.48,
        title=f"Emission Distribution Across {len(hotspot_df)} Sources"
    )

    fig_donut.update_traces(
        textposition="inside",
        textinfo="percent"
    )

    st.plotly_chart(
        fig_donut,
        width="stretch"
    )

st.caption(
    "Showing all returned distinct scope and activity combinations, "
    "based on source-reported emissions."
)


# ---------------- CHART 3: EMISSION INTENSITY ----------------

st.divider()
st.header("3. Emission Intensity")

st.write(
    "Emission intensity measures reported emissions relative to "
    "a verified business production or output metric."
)

if intensity["status"] == "success":

    st.success("Illustrative demo emission intensity calculated.")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Emission Intensity",
        f'{intensity["emission_intensity"]:.3f} tCO₂/tonne'
    )

    col2.metric(
        "Total Emissions",
        f'{intensity["total_emissions_tco2"]:,.0f} tCO₂'
    )

    col3.metric(
        "Steel Production",
        f'{intensity["production_quantity"]:,.0f} tonnes'
    )

    st.info(
        "Illustrative demo calculation only. "
        "These figures are not actual company emissions."
    )

elif intensity["status"] == "data_required":

    st.warning(
        "Emission intensity is currently unavailable because "
        "verified business output data is required."
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Emission Intensity",
        "Pending"
    )

    col2.metric(
        "Business Metrics",
        "Not Verified"
    )

    col3.metric(
        "Calculation Status",
        "Awaiting Data"
    )

    st.subheader("Required Data")

    for item in intensity["required_data"]:
        st.write(f"• {item}")

    st.info(
        "Once verified business output data and the corresponding "
        "emissions period are available, emission intensity can be "
        "calculated without using assumed values."
    )

elif intensity["status"] == "data_review_required":

    st.warning(intensity["message"])

    col1, col2, col3 = st.columns(3)

    col1.metric("Emission Intensity", "Pending")
    col2.metric("Business Metrics", "Submitted")
    col3.metric("Calculation Status", "Under Review")

    st.info(
        "Validate business metric units, reporting periods and "
        "their alignment with emission records before calculating "
        "emission intensity."
    )

else:
    st.info(intensity["message"])
# ---------------- CHART 4: MONTHLY TREND ----------------

st.divider()
st.header("4. Monthly Emissions Trend")

monthly_df = pd.DataFrame(monthly["monthly_data"])

if not monthly_df.empty:

    monthly_df["month_date"] = pd.to_datetime(
        monthly_df["month"],
        format="%Y-%m"
    )

    monthly_df = monthly_df.sort_values("month_date")

    monthly_df["month_name"] = monthly_df["month_date"].dt.strftime(
        "%b %Y"
    )

    fig_monthly = px.line(
        monthly_df,
        x="month_name",
        y="reported_emissions_tco2",
        markers=True,
        title="Monthly Scope 3 Reported Emissions — 2024",
        labels={
            "month_name": "Reporting Month",
            "reported_emissions_tco2": "Reported Emissions (tCO2)"
        },
        custom_data=["record_count"]
    )

    fig_monthly.update_traces(
        line=dict(width=3),
        marker=dict(size=9),
        hovertemplate=(
            "<b>%{x}</b><br>"
            "Reported Emissions: %{y:,.2f} tCO2<br>"
            "Records: %{customdata[0]}<extra></extra>"
        )
    )

    fig_monthly.update_layout(
        height=480,
        xaxis_title="Month",
        yaxis_title="Reported Emissions (tCO2)",
        hovermode="x unified"
    )

    st.plotly_chart(
        fig_monthly,
        width="stretch"
    )

    st.caption(
        "Monthly Scope 3 totals based on source-reported emissions "
        "for January–December 2024."
    )

else:
    st.info("Monthly emissions data is not available.")

# ---------------- CHART 5: FACTOR VALIDITY ----------------

st.divider()
st.header("5. Emission Factor Validity")

st.write(
    "Historical emission-factor validity is checked using "
    "effective-from and effective-to dates."
)

col1, col2, col3 = st.columns(3)

col1.metric(
    "Total Factors",
    factor_validity["total_factors"]
)

col2.metric(
    "Validity Known",
    factor_validity["validity_known"]
)

col3.metric(
    "Validity Unknown",
    factor_validity["validity_unknown"]
)

if factor_validity["validity_unknown"] > 0:

    st.warning(
        "Historical factor validity requires review."
    )

    validity_percentage = (
        factor_validity["validity_unknown"]
        / factor_validity["total_factors"]
        * 100
        if factor_validity["total_factors"] > 0
        else 0
    )

    st.progress(
        factor_validity["validity_known"]
        / factor_validity["total_factors"]
        if factor_validity["total_factors"] > 0
        else 0
    )

    st.write(
        f"**{validity_percentage:.1f}% of factors have unknown "
        "effective-date status.**"
    )

    st.info(factor_validity["message"])

    st.caption(
        "The original workbook does not provide effective-from "
        "dates. No historical dates have been assumed or invented."
    )

else:
    st.success(factor_validity["message"])
# ---------------- CHART 6: YEAR-OVER-YEAR ANALYSIS ----------------

st.divider()
st.header("6. Year-over-Year Analysis (Illustrative Demo)")

if yoy["status"] == "success":

    st.success("Year-over-Year comparison generated.")

    st.warning(
        "Illustrative demo data only — not actual company emissions."
    )

    comparison = yoy["year_over_year"]

    col1, col2 = st.columns(2)

    with col1:
        st.metric(
            "Scope 1 Change",
            f'{comparison["Scope 1"]["change_percent"]:.1f}%'
        )

    with col2:
        st.metric(
            "Scope 2 Change",
            f'{comparison["Scope 2"]["change_percent"]:.1f}%'
        )

    st.subheader("Annual Scope 1 and Scope 2 Emissions")

    yoy_df = pd.DataFrame(yoy["comparison_data"])

    fig_yoy = px.bar(
        yoy_df,
        x="year",
        y=["scope_1", "scope_2"],
        barmode="stack",
        labels={
            "year": "Financial Year",
            "value": "Emissions (tCO₂)",
            "variable": "Emission Scope"
        },
        title="FY2023 vs FY2024 Emissions"
    )

    fig_yoy.update_layout(
        legend_title_text="Emission Scope",
        xaxis_title="Financial Year",
        yaxis_title="Emissions (tCO₂)"
    )

    st.plotly_chart(fig_yoy, width="stretch")
    st.caption(
        "FY2023 and FY2024 values are illustrative demo data, "
        "not company-reported historical emissions."
    )

elif yoy["status"] == "comparison_data_insufficient":

    st.warning(yoy["message"])

    st.subheader("Available Reporting Periods")

    available_periods = yoy.get("available_periods", {})

    for scope_name in ["Scope 1", "Scope 2", "Scope 3"]:

        st.markdown(f"**{scope_name}**")

        periods = available_periods.get(scope_name, [])

        if periods:
            for period in periods:
                st.write(f"- {period}")
        else:
            st.write("No periods available")

    st.subheader("Requirements for YoY Analysis")

    for requirement in yoy.get("data_requirements", []):
        st.write(f"- {requirement}")

else:
    st.info(yoy.get("message", "YoY data unavailable."))

# ---------------- FOOTER ----------------

st.divider()

st.caption(
    "CarbonTrack AI | Carbon Emissions Reporting Platform"
)

st.caption(
    "Analytics use source-reported emissions. "
    "Emission-factor units and methodology require validation."
)
