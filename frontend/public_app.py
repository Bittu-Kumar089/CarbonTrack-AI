
import streamlit as st
import pandas as pd
import plotly.express as px

st.set_page_config(
    page_title="CarbonTrack AI",
    page_icon="🌱",
    layout="wide"
)

# -------------------------------------------------
# CUSTOM STYLING
# -------------------------------------------------

st.markdown("""
<style>
[data-testid="stMetricValue"] {
    font-size: clamp(16px, 1.8vw, 26px);
    white-space: nowrap;
    overflow: visible;
}
[data-testid="stMetricLabel"] {
    font-size: 14px;
}
[data-testid="stMetric"] {
    padding: 8px 4px;
}
</style>
""", unsafe_allow_html=True)

# -------------------------------------------------
# HEADER
# -------------------------------------------------

st.title("🌱 CarbonTrack AI")
st.subheader("Carbon Emissions Reporting Platform")

st.caption("AI-assisted emissions monitoring and analytics")

# -------------------------------------------------
# ILLUSTRATIVE DEMO DATA
# -------------------------------------------------

emissions = pd.DataFrame({
    "Scope": ["Scope 1", "Scope 2", "Scope 3"],
    "Emissions (tCO2e)": [9000, 4500, 12000]
})

total_emissions = emissions["Emissions (tCO2e)"].sum()

# -------------------------------------------------
# EMISSIONS OVERVIEW
# -------------------------------------------------

st.divider()
st.header("Emissions Overview")

c1, c2, c3, c4 = st.columns(4)

c1.metric("Total Emissions", f"{total_emissions:,.0f} tCO2e")
c2.metric("Scope 1", "9,000 tCO2e")
c3.metric("Scope 2", "4,500 tCO2e")
c4.metric("Scope 3", "12,000 tCO2e")

# -------------------------------------------------
# EMISSIONS BY SCOPE
# -------------------------------------------------

st.divider()
st.header("Emissions by Scope")

fig_scope = px.pie(
    emissions,
    names="Scope",
    values="Emissions (tCO2e)",
    hole=0.45,
    title="Scope-wise Emissions Distribution"
)

st.plotly_chart(fig_scope, use_container_width=True)

# -------------------------------------------------
# MONTHLY EMISSIONS TREND
# -------------------------------------------------

st.divider()
st.header("Monthly Emissions Trend")

monthly = pd.DataFrame({
    "Month": [
        "Jan", "Feb", "Mar", "Apr", "May", "Jun",
        "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"
    ],
    "Scope 1": [700, 680, 750, 720, 760, 740, 780, 790, 750, 770, 730, 830],
    "Scope 2": [350, 340, 370, 360, 380, 370, 390, 400, 380, 390, 370, 400],
    "Scope 3": [900, 920, 950, 930, 980, 960, 1000, 1020, 980, 1010, 990, 1050]
})

monthly_long = monthly.melt(
    id_vars="Month",
    var_name="Scope",
    value_name="Emissions (tCO2e)"
)

fig_monthly = px.line(
    monthly_long,
    x="Month",
    y="Emissions (tCO2e)",
    color="Scope",
    markers=True,
    title="Monthly Emissions Analysis"
)

st.plotly_chart(fig_monthly, use_container_width=True)

# -------------------------------------------------
# EMISSION SOURCE HOTSPOTS
# -------------------------------------------------

st.divider()
st.header("Emission Source Hotspots")

hotspots = pd.DataFrame({
    "Source": [
        "Fuel Consumption",
        "Purchased Electricity",
        "Transportation",
        "Industrial Processes",
        "Waste Management"
    ],
    "Emissions (tCO2e)": [6500, 4500, 5200, 6000, 1300]
})

fig_hotspots = px.bar(
    hotspots.sort_values("Emissions (tCO2e)"),
    x="Emissions (tCO2e)",
    y="Source",
    orientation="h",
    title="Emission Contribution by Source"
)

st.plotly_chart(fig_hotspots, use_container_width=True)

# -------------------------------------------------
# EMISSION INTENSITY
# -------------------------------------------------

st.divider()
st.header("Emission Intensity")

production = 50000
intensity = total_emissions / production

c1, c2 = st.columns(2)

c1.metric("Production Quantity", f"{production:,} tonnes")
c2.metric("Emission Intensity", f"{intensity:.3f} tCO2e/tonne")

st.caption(
    "Intensity = Total emissions / Production quantity"
)

# -------------------------------------------------
# YEAR-OVER-YEAR COMPARISON
# -------------------------------------------------

st.divider()
st.header("Year-over-Year Comparison")

yoy = pd.DataFrame({
    "Year": ["FY2023", "FY2024"],
    "Scope 1": [10000, 9000],
    "Scope 2": [5000, 4500]
})

yoy_long = yoy.melt(
    id_vars="Year",
    var_name="Scope",
    value_name="Emissions (tCO2e)"
)

fig_yoy = px.bar(
    yoy_long,
    x="Year",
    y="Emissions (tCO2e)",
    color="Scope",
    barmode="group",
    title="Annual Emissions Comparison"
)

st.plotly_chart(fig_yoy, use_container_width=True)

# -------------------------------------------------
# FOOTER
# -------------------------------------------------

st.divider()

st.caption(
    "CarbonTrack AI | Public Portfolio Demonstration"
)

st.caption(
    "Note: Figures are illustrative sample data and do not "
    "represent actual company emissions."
)
