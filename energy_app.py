import streamlit as st
import pandas as pd
import numpy as np
import altair as alt
from datetime import datetime, timedelta

# --------------------------------------------------
# BASIC CONFIG
# --------------------------------------------------
st.set_page_config(
    page_title="EcoSense | Smart Building Energy AI",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ---------- GLOBAL CSS (to look like your design) ----------
st.markdown(
    """
    <style>
    /* Remove padding at top */
    .main .block-container {
        padding-top: 1.5rem;
        padding-bottom: 1.5rem;
        max-width: 1200px;
    }

    /* Sidebar styling */
    [data-testid="stSidebar"] {
        background-color: #081527;
        padding-top: 1rem;
    }

    .sidebar-title {
        font-size: 26px;
        font-weight: 700;
        color: #ffffff;
        padding-left: 0.5rem;
        padding-bottom: 0.5rem;
    }

    .sidebar-subtitle {
        font-size: 12px;
        color: #9aa4b2;
        padding-left: 0.5rem;
        padding-bottom: 1.5rem;
    }

    div[data-testid="stMetricValue"] {
        font-size: 28px;
    }

    /* Card style */
    .card {
        background-color: #ffffff;
        border-radius: 16px;
        padding: 20px 24px;
        box-shadow: 0 8px 20px rgba(15, 23, 42, 0.08);
        border: 1px solid #e5e7eb;
    }

    .card-soft {
        background-color: #f9fafb;
        border-radius: 16px;
        padding: 18px 20px;
        border: 1px solid #e5e7eb;
    }

    .kpi-card {
        border-radius: 18px;
        padding: 18px 22px;
        background: linear-gradient(135deg,#2563eb,#4f46e5);
        color: white;
    }

    .kpi-card-light {
        border-radius: 18px;
        padding: 18px 22px;
        background: #ffffff;
        border: 1px solid #e5e7eb;
    }

    .kpi-label {
        font-size: 13px;
        text-transform: uppercase;
        opacity: 0.85;
        letter-spacing: 0.08em;
    }

    .kpi-value {
        font-size: 30px;
        font-weight: 700;
        margin-top: 4px;
    }

    .kpi-subtext {
        font-size: 13px;
        opacity: 0.9;
        margin-top: 4px;
    }

    .rec-badge {
        display: inline-block;
        padding: 2px 8px;
        border-radius: 999px;
        font-size: 11px;
        margin-bottom: 4px;
        background-color: #eef2ff;
        color: #4338ca;
        font-weight: 500;
    }

    .impact-high { color: #b91c1c; }
    .impact-medium { color: #92400e; }
    .impact-low { color: #047857; }

    .toggle-label {
        font-weight: 600;
        margin-bottom: -6px;
    }

    .system-status {
        position: fixed;
        bottom: 1rem;
        left: 0.75rem;
        font-size: 12px;
        color: #e5e7eb;
    }

    </style>
    """,
    unsafe_allow_html=True,
)

# --------------------------------------------------
# CORE ENERGY MODEL
# --------------------------------------------------
BUILDING_FACTORS = {
    "Residential": 15,
    "Commercial": 120,
    "Industrial": 450,
    "Educational": 80,
}


def predict_energy(building_type, temp, humidity, occupancy, appliance_usage, hour, weekday):
    base_load = BUILDING_FACTORS[building_type]

    # Temperature Factor (Optimal 21C)
    optimal_temp = 21
    temp_diff = abs(temp - optimal_temp)
    temp_factor = 1 + (temp_diff ** 2) * 0.005

    # Humidity Factor
    humidity_factor = 1 + ((humidity - 60) * 0.002) if humidity > 60 else 1

    # Occupancy Factor
    occupancy_factor = 1 + (occupancy / 100) * 0.5

    # Appliance Factor
    appliance_factor = 1 + (appliance_usage / 100) * 0.8

    # Time of Day Factor
    time_factor = 1.0
    if building_type in ["Commercial", "Educational"]:
        if 8 <= hour <= 18:
            time_factor = 1.5
        else:
            time_factor = 0.4
    elif building_type == "Residential":
        if (6 <= hour <= 9) or (17 <= hour <= 22):
            time_factor = 1.4
        elif (hour >= 23) or (hour <= 5):
            time_factor = 0.5
        else:
            time_factor = 0.8
    else:  # Industrial
        if 6 <= hour <= 22:
            time_factor = 1.2
        else:
            time_factor = 0.9

    # Weekday Factor (0=Sunday, 6=Saturday)
    is_weekend = weekday in [0, 6]
    weekend_factor = 0.3 if is_weekend and building_type in ["Commercial", "Educational"] else 1.0

    predicted_kwh = (
        base_load
        * temp_factor
        * humidity_factor
        * occupancy_factor
        * appliance_factor
        * time_factor
        * weekend_factor
    )

    # Add slight randomness
    predicted_kwh += (np.random.random() - 0.5) * (base_load * 0.05)

    cost = predicted_kwh * 0.15
    carbon = predicted_kwh * 0.4
    max_load = base_load * 3
    efficiency_score = max(0, min(100, 100 - (predicted_kwh / max_load) * 80))

    return {
        "predicted_kwh": round(predicted_kwh, 2),
        "cost": round(cost, 2),
        "carbon": round(carbon, 2),
        "efficiency": int(efficiency_score),
    }


def get_recommendations(inputs, prediction):
    recs = []

    # HVAC
    if inputs["temp"] > 25:
        recs.append(
            {
                "category": "Cooling",
                "text": "High external temperature. Set AC to 24°C to save ~10%.",
                "impact": "High",
                "saving": prediction["predicted_kwh"] * 0.1,
            }
        )
        if inputs["occupancy"] < 30:
            recs.append(
                {
                    "category": "Cooling",
                    "text": "Low occupancy. Consolidate zones and turn off unused AC zones.",
                    "impact": "High",
                    "saving": prediction["predicted_kwh"] * 0.15,
                }
            )

    # Humidity
    if inputs["humidity"] > 70:
        recs.append(
            {
                "category": "HVAC",
                "text": "High humidity detected. Prefer dehumidifier mode over aggressive cooling.",
                "impact": "Medium",
                "saving": prediction["predicted_kwh"] * 0.03,
            }
        )

    # General low efficiency
    if prediction["efficiency"] < 40:
        recs.append(
            {
                "category": "General",
                "text": "Overall energy efficiency is low. Audit standby power and non-critical loads.",
                "impact": "Medium",
                "saving": prediction["predicted_kwh"] * 0.05,
            }
        )

    # Weekends
    if inputs["building_type"] == "Commercial" and inputs["weekday"] in [0, 6]:
        recs.append(
            {
                "category": "General",
                "text": "Weekend mode: enable deep sleep profiles for all non-essential systems.",
                "impact": "High",
                "saving": prediction["predicted_kwh"] * 0.2,
            }
        )

    return recs


# --------------------------------------------------
# SIDEBAR (GLOBAL)
# --------------------------------------------------
with st.sidebar:
    st.markdown("<div class='sidebar-title'>EcoSense</div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='sidebar-subtitle'>Smart building energy prediction & optimization.</div>",
        unsafe_allow_html=True,
    )

    page = st.radio(
        "Navigation",
        ["Dashboard", "Analysis", "Settings"],
        label_visibility="collapsed",
    )

    st.markdown(
        "<div class='system-status'>⚡ System Status: <span style='color:#4ade80'>Stable</span></div>",
        unsafe_allow_html=True,
    )


# --------------------------------------------------
# DASHBOARD PAGE
# --------------------------------------------------
def render_dashboard():
    # --- Sidebar input controls (for this page) ---
    with st.sidebar:
        st.markdown("### Input Parameters")

        building_type = st.selectbox(
            "Building Type", ["Commercial", "Residential", "Industrial", "Educational"]
        )

        st.markdown("##### Conditions")
        temp = st.slider("Temperature (°C)", -10, 40, 22)
        humidity = st.slider("Humidity (%)", 0, 100, 45)

        st.markdown("##### Usage")
        occupancy = st.slider("Occupancy Level (%)", 0, 100, 60)
        appliance_usage = st.slider("Appliance Load (%)", 0, 100, 50)

        st.markdown("##### Time")
        hour = st.number_input("Hour of Day", 0, 23, 14)
        weekday = st.selectbox(
            "Day of Week",
            options=[0, 1, 2, 3, 4, 5, 6],
            format_func=lambda x: [
                "Sunday",
                "Monday",
                "Tuesday",
                "Wednesday",
                "Thursday",
                "Friday",
                "Saturday",
            ][x],
        )

    # --- Main content ---
    st.markdown("### Energy Dashboard")
    st.caption("Real-time prediction and optimization engine.")

    inputs = {
        "building_type": building_type,
        "temp": temp,
        "humidity": humidity,
        "occupancy": occupancy,
        "appliance_usage": appliance_usage,
        "hour": hour,
        "weekday": weekday,
    }

    pred = predict_energy(
        building_type, temp, humidity, occupancy, appliance_usage, hour, weekday
    )

    next_hour = (hour + 1) % 24
    next_weekday = (weekday + 1) % 7 if hour == 23 else weekday
    next_pred = predict_energy(
        building_type, temp, humidity, occupancy, appliance_usage, next_hour, next_weekday
    )

    # KPI ROW
    kpi_col1, kpi_col2, kpi_col3 = st.columns([1.2, 1, 1])

    with kpi_col1:
        st.markdown(
            f"""
            <div class="kpi-card">
                <div class="kpi-label">Predicted Consumption</div>
                <div class="kpi-value">{pred['predicted_kwh']} kWh</div>
                <div class="kpi-subtext">🔵 Current load estimate<br/>
                Next hour: {round(next_pred['predicted_kwh'], 2)} kWh
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with kpi_col2:
        st.markdown(
            f"""
            <div class="kpi-card-light">
                <div class="kpi-label">Efficiency Score</div>
                <div class="kpi-value" style="color:#dc2626;">{pred['efficiency']} / 100</div>
                <div class="kpi-subtext">Lower score indicates high optimization potential.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with kpi_col3:
        st.markdown(
            f"""
            <div class="kpi-card-light">
                <div class="kpi-label">Est. Cost & Carbon</div>
                <div class="kpi-value">${pred['cost']}</div>
                <div class="kpi-subtext">🌱 {pred['carbon']} kg CO₂</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.write("")  # small spacer

    # MAIN 2-COLUMN LAYOUT
    left, right = st.columns([1.8, 1])

    # ----- LEFT: INPUT CARD + CHART -----
    with left:
        # chart card
        st.markdown("<div class='card'>", unsafe_allow_html=True)
        st.markdown("#### Energy Usage Trend")
        st.caption("Simulated actual vs predicted usage for the last 24 hours.")

        hours = pd.date_range(end=datetime.now(), periods=24, freq="h")
        base = pred["predicted_kwh"]
        df = pd.DataFrame(
            {
                "Time": hours,
                "Actual Usage": [base * (0.8 + np.random.rand() * 0.4) for _ in range(24)],
                "Predicted Usage": [
                    base * (0.9 + np.random.rand() * 0.2) for _ in range(24)
                ],
            }
        )
        df_melt = df.melt("Time", var_name="Type", value_name="kWh")

        chart = (
            alt.Chart(df_melt)
            .mark_area(opacity=0.6)
            .encode(
                x=alt.X("Time:T", title="Time"),
                y=alt.Y("kWh:Q", title="kWh"),
                color=alt.Color("Type:N", title=""),
                tooltip=["Time", "Type", "kWh"],
            )
            .properties(height=330)
        )
        st.altair_chart(chart, use_container_width=True)

        st.markdown("</div>", unsafe_allow_html=True)

    # ----- RIGHT: RECOMMENDATIONS -----
    with right:
        st.markdown("<div class='card'>", unsafe_allow_html=True)
        st.markdown("#### AI Recommendations")
        st.caption("Context-aware suggestions based on current conditions.")

        recs = get_recommendations(inputs, pred)

        if recs:
            for rec in recs:
                impact_class = (
                    "impact-high"
                    if rec["impact"] == "High"
                    else "impact-medium"
                    if rec["impact"] == "Medium"
                    else "impact-low"
                )
                st.markdown(
                    f"""
                    <div class="card-soft" style="margin-bottom:10px;">
                        <span class="rec-badge">{rec['category']}</span>
                        <div style="font-size:14px; font-weight:600; margin-bottom:2px;">
                            {rec['text']}
                        </div>
                        <div style="font-size:12px;">
                            <span class="{impact_class}">{rec['impact']} impact</span>
                            &nbsp;•&nbsp;
                            Potential saving: <span style="color:#16a34a;">-{round(rec['saving'],1)} kWh</span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        else:
            st.success("System running optimally under current conditions. 🎉")

        st.markdown("</div>", unsafe_allow_html=True)


# --------------------------------------------------
# ANALYSIS PAGE
# --------------------------------------------------
def render_analysis():
    st.markdown("### Analysis Center")
    st.caption("Deep dive into consumption patterns and model insights.")

    # Time range selection
    btn_col1, btn_col2, btn_col3 = st.columns(3)
    with btn_col1:
        range_choice = st.radio(
            "Range",
            ["Last 24h", "Last 7 days", "Last 30 days"],
            index=1,
            horizontal=True,
            label_visibility="collapsed",
        )

    # Determine periods
    if range_choice == "Last 24h":
        periods = 24
        freq = "h"
    elif range_choice == "Last 7 days":
        periods = 7 * 24
        freq = "h"
    else:
        periods = 30
        freq = "D"

    now = datetime.now()
    idx = pd.date_range(end=now, periods=periods, freq=freq)

    base = 220
    data = pd.DataFrame(
        {
            "Time": idx,
            "Actual Usage": base
            + np.sin(np.linspace(0, 12, len(idx))) * 25
            + np.random.randn(len(idx)) * 8,
            "Predicted Usage": base
            + np.sin(np.linspace(0, 12, len(idx))) * 20
            + np.random.randn(len(idx)) * 6,
        }
    )

    # TOP CHART
    st.markdown("<div class='card'>", unsafe_allow_html=True)
    st.markdown("#### Energy Consumption Trend")
    st.caption("Actual vs predicted usage over the selected range.")

    melt = data.melt("Time", var_name="Type", value_name="kWh")
    trend_chart = (
        alt.Chart(melt)
        .mark_line(interpolate="monotone")
        .encode(
            x=alt.X("Time:T", title="Time"),
            y=alt.Y("kWh:Q", title="Energy (kWh)"),
            color=alt.Color("Type:N", title=""),
            tooltip=["Time", "Type", "kWh"],
        )
        .properties(height=340)
    )
    st.altair_chart(trend_chart, use_container_width=True)
    st.markdown("</div>", unsafe_allow_html=True)

    st.write("")

    # LOWER 2 COLUMNS
    c1, c2 = st.columns(2)

    with c1:
        st.markdown("<div class='card'>", unsafe_allow_html=True)
        st.markdown("#### Model Feature Importance")
        st.caption("Which factors are driving consumption the most?")

        feat_data = pd.DataFrame(
            {
                "Factor": [
                    "Occupancy",
                    "Temperature",
                    "Appliance Load",
                    "Time of Day",
                    "Humidity",
                ],
                "Importance": [35, 25, 20, 15, 5],
            }
        )

        bar_chart = (
            alt.Chart(feat_data)
            .mark_bar()
            .encode(
                x=alt.X("Importance:Q", title="Relative Importance (%)"),
                y=alt.Y("Factor:N", sort="-x", title="Feature"),
                tooltip=["Factor", "Importance"],
            )
            .properties(height=280)
        )
        st.altair_chart(bar_chart, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    with c2:
        st.markdown("<div class='card'>", unsafe_allow_html=True)
        st.markdown("#### Efficiency Distribution")
        st.caption("Hourly efficiency scores over the last 24 hours.")

        hours = pd.date_range(end=datetime.now(), periods=24, freq="h")
        eff_df = pd.DataFrame(
            {"Hour": hours, "Efficiency": 60 + np.random.rand(24) * 35}
        )

        eff_chart = (
            alt.Chart(eff_df)
            .mark_bar()
            .encode(
                x=alt.X("Hour:T", title="Hour"),
                y=alt.Y("Efficiency:Q", title="Score"),
                tooltip=["Hour", "Efficiency"],
            )
            .properties(height=280)
        )
        st.altair_chart(eff_chart, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)


# --------------------------------------------------
# SETTINGS PAGE
# --------------------------------------------------
def render_settings():
    st.markdown("### Settings")
    st.caption("Configure your building profile and notification preferences.")

    st.markdown("<div class='card'>", unsafe_allow_html=True)
    st.markdown("#### Notifications")
    st.caption("Manage how you receive alerts and recommendations.")

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("<div class='toggle-label'>High Energy Alerts</div>", unsafe_allow_html=True)
        high_alerts = st.toggle("Get notified when usage exceeds predicted bounds.", value=True)

        st.markdown("<div class='toggle-label'>Weekly Reports</div>", unsafe_allow_html=True)
        weekly_reports = st.toggle("Receive a weekly summary of performance.", value=True)

    with col2:
        st.markdown("<div class='toggle-label'>Smart Device Integration</div>", unsafe_allow_html=True)
        smart_integration = st.toggle(
            "Allow AI to automatically adjust connected thermostats.", value=False
        )

    st.markdown("</div>", unsafe_allow_html=True)

    st.write("")

    st.markdown("<div class='card'>", unsafe_allow_html=True)
    st.markdown("#### Data Management")
    st.caption("Export your data or reset the learning model.")

    # Fake sample data to export
    sample_hours = pd.date_range(end=datetime.now(), periods=48, freq="h")
    export_df = pd.DataFrame(
        {
            "timestamp": sample_hours,
            "consumption_kwh": 200 + np.random.randn(len(sample_hours)) * 15,
            "predicted_kwh": 205 + np.random.randn(len(sample_hours)) * 12,
        }
    )

    csv = export_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        "📤 Export Historical Data (CSV)",
        data=csv,
        file_name="ecosense_history.csv",
        mime="text/csv",
    )

    reset = st.button("🧹 Reset Learning Model", type="secondary")
    if reset:
        st.warning("Model reset scheduled. It will relearn from new data streams.")

    st.markdown("</div>", unsafe_allow_html=True)


# --------------------------------------------------
# ROUTER
# --------------------------------------------------
if page == "Dashboard":
    render_dashboard()
elif page == "Analysis":
    render_analysis()
else:
    render_settings()

