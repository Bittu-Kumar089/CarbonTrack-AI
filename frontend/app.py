
import os
import streamlit as st
import requests
import pandas as pd
import plotly.express as px

# Local development and Docker API configuration
API_URL = os.getenv("API_URL", "http://127.0.0.1:8010")

st.set_page_config(
    page_title="CarbonTrack AI",
    page_icon="🌱",
    layout="wide"
)

# ---------------- PAGE HEADER ----------------

st.title("🌱 CarbonTrack AI")
st.subheader("Carbon Emissions Reporting Platform")

st.write(
    "Monitor reported emissions, explore emission sources "
    "and analyse available reporting periods."
)

# ---------------- API CONNECTION ----------------

def get_api_data(endpoint):
    response = requests.get(
        f"{API_URL}{endpoint}",
        timeout=15
    )
    response.raise_for_status()
    return response.json()


try:
    health = get_api_data("/health")
    summary = get_api_data("/api/summary")
    hotspots = get_api_data("/api/analytics/hotspots?limit=10")
    monthly = get_api_data("/api/analytics/monthly-trend")
    intensity = get_api_data("/api/analytics/emission-intensity")
    yoy = get_api_data("/api/analytics/year-over-year")

    factor_validity = get_api_data(
        "/api/analytics/factor-validity-status"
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
                        f"{API_URL}{endpoint}",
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

# ---------------- KPI CARDS ----------------

st.header("Emissions Overview")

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
            "reported_emissions_tco2": "Reported Emissions (tCO₂)"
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
        title="Top 10 Emission Activities"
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
    "Distribution is based on the top 10 activities returned by the API, "
    "not the complete source distribution."
)


# ---------------- CHART 3: EMISSION INTENSITY ----------------

st.divider()
st.header("3. Emission Intensity")

if intensity["status"] == "data_required":

    st.warning(
        "Emission intensity cannot currently be calculated."
    )

    col1, col2 = st.columns(2)

    with col1:
        st.metric("Emission Intensity", "Not Available")

    with col2:
        st.metric("Business Metrics Records", "Data not verified")

    st.write("Required business data:")

    for item in intensity["required_data"]:
        st.write(f"- {item}")

else:
    st.info(intensity["message"])


# ---------------- CHART 4: MONTHLY TREND ----------------

st.divider()
st.header("4. Monthly Emissions Trend")

monthly_df = pd.DataFrame(monthly["monthly_data"])

if not monthly_df.empty:

    fig_monthly = px.line(
        monthly_df,
        x="month",
        y="reported_emissions_tco2",
        markers=True,
        title="Monthly Scope 3 Reported Emissions - 2024",
        labels={
            "month": "Month",
            "reported_emissions_tco2": "Reported Emissions (tCO₂)"
        }
    )

    st.plotly_chart(
        fig_monthly,
        width="stretch"
    )


# ---------------- CHART 5: FACTOR VALIDITY ----------------

st.divider()
st.header("5. Emission Factor Validity")

st.write(
    "This section checks whether emission-factor effective dates "
    "are available for historical accuracy verification."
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

    st.warning(factor_validity["message"])

    st.caption(
        "The source workbook does not provide effective-from dates. "
        "No dates have been assumed or invented."
    )

else:
    st.success(factor_validity["message"])


# ---------------- YOY DATA STATUS ----------------

st.divider()
st.header("6. Year-over-Year Analysis")

if yoy["status"] == "comparison_data_insufficient":

    st.warning(
        "Year-over-year comparison is unavailable because "
        "comparable calendar-year data is missing."
    )

    st.write("Data requirements:")

    for requirement in yoy["data_requirements"]:
        st.write(f"- {requirement}")


# ---------------- FOOTER ----------------

st.divider()

st.caption(
    "CarbonTrack AI | Carbon Emissions Reporting Platform"
)

st.caption(
    "Analytics use source-reported emissions. "
    "Emission-factor units and methodology require validation."
)
