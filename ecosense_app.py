import streamlit as st
import pandas as pd
import numpy as np
import altair as alt
from datetime import datetime, timedelta

# ============================================================
#  Basic App Config
# ============================================================
st.set_page_config(
    page_title="EcoSense | Smart Building Energy AI",
    page_icon="⚡",
    layout="wide",
)

# ============================================================
#  Global CSS Styling  (UI look like your screenshots)
# ============================================================
st.markdown(
    """
<style>
    /* Page background */
    body {
        background-color: #f3f6fd;
    }

    .main .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
        max-width: 1200px;
    }

    /* Sidebar */
    [data-testid="stSidebar"] {
        background-color: #0b1220;
    }

    .sidebar-title {
        font-size: 24px;
        font-weight: 700;
        color: #ffffff;
        padding: 10px 5px 5px 5px;
    }

    .sidebar-subtitle {
        font-size: 12px;
        color: #a5b4fc;
        padding-left: 5px;
        margin-bottom: 10px;
    }

    /* Cards */
    .card {
        background: #ffffff;
        border-radius: 18px;
        padding: 22px 24px;
        box-shadow: 0 12px 30px rgba(15, 23, 42, 0.08);
        margin-bottom: 18px;
    }

    .metric-card {
        background: linear-gradient(135deg, #2563eb, #4f46e5);
        border-radius: 18px;
        padding: 18px 20px;
        color: white;
        box-shadow: 0 10px 25px rgba(37, 99, 235, 0.4);
    }

    .metric-title {
        font-size: 13px;
        opacity: 0.9;
    }

    .metric-value {
        font-size: 32px;
        font-weight: 700;
        margin-top: 4px;
    }

    .metric-caption {
        font-size: 12px;
        opacity: 0.85;
        margin-top: 4px;
    }

    .metric-plain {
        background: #ffffff;
        border-radius: 18px;
        padding: 18px 20px;
        box-shadow: 0 8px 18px rgba(15, 23, 42, 0.06);
    }

    /* Metrics widget tweak */
    div[data-testid="stMetricValue"] {
        font-size: 26px !important;
    }

    /* Recommendation pill */
    .rec-pill {
        display: inline-block;
        padding: 2px 10px;
        border-radius: 999px;
        font-size: 11px;
        border: 1px solid #e5e7eb;
        margin-right: 6px;
    }

    .rec-badge {
        display: inline-block;
        padding: 2px 9px;
        border-radius: 999px;
        font-size: 11px;
        background: #eef2ff;
        color: #4338ca;
        margin-right: 6px;
    }

    .toggle-label {
        font-weight: 600;
        margin-bottom: 2px;
    }
</style>
""",
    unsafe_allow_html=True,
)

# ============================================================
#  Energy Model Logic (your original model)
# ============================================================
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

    # Weekday Factor (0 = Sunday, 6 = Saturday)
    is_weekend = weekday in [0, 6]
    weekend_factor = 0.3 if is_weekend and building_type in ["Commercial", "Educational"] else 1.0

    # Total Calculation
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

    # Metrics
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
                "text": "High external temperature. Set AC setpoint to 24°C to save ~10%.",
                "impact": "High",
                "saving": prediction["predicted_kwh"] * 0.10,
            }
        )
        if inputs["occupancy"] < 30:
            recs.append(
                {
                    "category": "Cooling",
                    "text": "Low occupancy. Consolidate zones and switch off unused AHUs.",
                    "impact": "High",
                    "saving": prediction["predicted_kwh"] * 0.15,
                }
            )

    # Humidity
    if inputs["humidity"] > 70:
        recs.append(
            {
                "category": "HVAC",
                "text": "High humidity detected. Use dehumidifier mode instead of aggressive cooling.",
                "impact": "Medium",
                "saving": prediction["predicted_kwh"] * 0.03,
            }
        )

    # Weekends
    if inputs["building_type"] == "Commercial" and inputs["weekday"] in [0, 6]:
        recs.append(
            {
                "category": "General",
                "text": "Weekend Mode: Ensure deep sleep schedule for non-critical systems.",
                "impact": "High",
                "saving": prediction["predicted_kwh"] * 0.20,
            }
        )

    # Generic recommendation if efficiency is low
    if prediction["efficiency"] < 50:
        recs.append(
            {
                "category": "General",
                "text": "Overall energy efficiency is low. Audit standby loads and plug devices.",
                "impact": "Medium",
                "saving": prediction["predicted_kwh"] * 0.05,
            }
        )

    return recs


def generate_history(hours_window: int, base_value: float):
    """Generate mock historical actual/predicted usage."""
    index = pd.date_range(end=datetime.now(), periods=hours_window, freq="h")
    actual = base_value * (0.85 + 0.35 * np.random.rand(len(index)))
    predicted = base_value * (0.9 + 0.25 * np.random.rand(len(index)))
    df = pd.DataFrame({"Time": index, "Actual Usage": actual, "Predicted Usage": predicted})
    return df


# ============================================================
#  Sidebar (Navigation)
# ============================================================
with st.sidebar:
    st.markdown("<div class='sidebar-title'>EcoSense</div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='sidebar-subtitle'>Smart Building Energy &amp; Analytics</div>",
        unsafe_allow_html=True,
    )

    page = st.radio("Navigation", ["Dashboard", "Analysis", "Settings"], index=0)

    st.markdown("---")
    st.markdown("**System Status**")
    st.write("🟢 Online")
    st.caption("Model running in simulation mode")

# ============================================================
#  DASHBOARD PAGE
# ============================================================
if page == "Dashboard":
    st.title("Energy Dashboard")
    st.caption("Real-time prediction and optimization engine.")

    # Layout: left = input card, right = KPI cards + recommendations
    left_col, right_col = st.columns([1.1, 1.9])

    # ------------- Input Card -------------
    with left_col:
        st.markdown("<div class='card'>", unsafe_allow_html=True)
        st.markdown("#### Input Parameters")
        st.caption("Adjust conditions to simulate consumption")

        building_type = st.selectbox(
            "Building Type",
            ["Commercial", "Residential", "Industrial", "Educational"],
            index=0,
        )

        temp = st.slider("Temperature (°C)", -10, 40, 22)
        humidity = st.slider("Humidity (%)", 0, 100, 45)
        occupancy = st.slider("Occupancy Level (%)", 0, 100, 60)
        appliance_usage = st.slider("Appliance Load (%)", 0, 100, 50)

        col_time1, col_time2 = st.columns(2)
        with col_time1:
            hour = st.number_input("Hour", min_value=0, max_value=23, value=14, step=1)
        with col_time2:
            weekday = st.selectbox(
                "Day",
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
                index=3,
            )

        st.markdown("</div>", unsafe_allow_html=True)

    # ------------- KPI + Recommendations -------------
    with right_col:
        # Calculate predictions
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
            building_type,
            temp,
            humidity,
            occupancy,
            appliance_usage,
            next_hour,
            next_weekday,
        )

        # KPI row
        k1, k2, k3 = st.columns([1.1, 1, 1])

        with k1:
            st.markdown("<div class='metric-card'>", unsafe_allow_html=True)
            st.markdown("<div class='metric-title'>Predicted Consumption</div>", unsafe_allow_html=True)
            st.markdown(
                f"<div class='metric-value'>{pred['predicted_kwh']} kWh</div>",
                unsafe_allow_html=True,
            )
            st.markdown(
                f"<div class='metric-caption'>⚡ Current Load · Next hour: "
                f"{next_pred['predicted_kwh']} kWh</div>",
                unsafe_allow_html=True,
            )
            st.markdown("</div>", unsafe_allow_html=True)

        with k2:
            st.markdown("<div class='metric-plain'>", unsafe_allow_html=True)
            st.metric("Efficiency Score", f"{pred['efficiency']}/100")
            st.markdown("</div>", unsafe_allow_html=True)

        with k3:
            st.markdown("<div class='metric-plain'>", unsafe_allow_html=True)
            st.metric("Est. Cost", f"${pred['cost']}")
            st.caption(f"{pred['carbon']} kg CO₂")
            st.markdown("</div>", unsafe_allow_html=True)

        st.markdown("")

        # Row: chart + recommendations
        c1, c2 = st.columns([1.6, 1.1])

        with c1:
            st.markdown("<div class='card'>", unsafe_allow_html=True)
            st.markdown("#### Energy Consumption Trend")
            st.caption("Actual vs Predicted usage over the last 24 hours (simulated).")

            hist_df = generate_history(24, pred["predicted_kwh"])
            df_melted = hist_df.melt("Time", var_name="Type", value_name="kWh")

            chart = (
                alt.Chart(df_melted)
                .mark_area(opacity=0.5)
                .encode(
                    x="Time:T",
                    y="kWh:Q",
                    color="Type:N",
                    tooltip=["Time:T", "Type:N", "kWh:Q"],
                )
                .properties(height=320)
            )

            st.altair_chart(chart, width="stretch")
            st.markdown("</div>", unsafe_allow_html=True)

        with c2:
            st.markdown("<div class='card'>", unsafe_allow_html=True)
            st.markdown("#### AI Recommendations")
            st.caption("Context-aware suggestions based on current conditions.")

            recs = get_recommendations(inputs, pred)

            if recs:
                for rec in recs:
                    st.markdown("---")
                    st.markdown(
                        f"<span class='rec-badge'>{rec['category']}</span>"
                        f"<span class='rec-pill'>{rec['impact']} impact</span>",
                        unsafe_allow_html=True,
                    )
                    st.write(rec["text"])
                    st.caption(
                        f"Potential Saving: -{round(rec['saving'], 1)} kWh"
                    )
            else:
                st.success("System running optimally. No critical actions suggested.")

            st.markdown("</div>", unsafe_allow_html=True)

    # Feature importance under everything
    st.markdown("<div class='card'>", unsafe_allow_html=True)
    st.markdown("#### Model Feature Importance")
    st.caption("Which factors are driving energy consumption most?")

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
            x="Importance:Q",
            y=alt.Y("Factor:N", sort="-x"),
            color="Factor:N",
            tooltip=["Factor", "Importance"],
        )
        .properties(height=260)
    )
    st.altair_chart(bar_chart, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

# ============================================================
#  ANALYSIS PAGE
# ============================================================
elif page == "Analysis":
    st.title("Analysis Center")
    st.caption("Deep dive into consumption patterns and model insights.")

    # Time range selector
    range_col1, _ = st.columns([1, 3])
    with range_col1:
        timeframe = st.radio(
            "Time Window",
            ["Last 24h", "Last 7 days", "Last 30 days"],
            horizontal=True,
        )

    if timeframe == "Last 24h":
        hours_window = 24
    elif timeframe == "Last 7 days":
        hours_window = 24 * 7
    else:
        hours_window = 24 * 30

    base_val = 220  # generic baseline
    hist_df = generate_history(hours_window, base_val)
    df_melted = hist_df.melt("Time", var_name="Type", value_name="kWh")

    # Top chart
    st.markdown("<div class='card'>", unsafe_allow_html=True)
    st.markdown("#### Energy Consumption Trend")
    st.caption("Actual vs Predicted usage over time (simulated data).")

    line_chart = (
        alt.Chart(df_melted)
        .mark_line()
        .encode(
            x="Time:T",
            y="kWh:Q",
            color="Type:N",
            tooltip=["Time:T", "Type:N", "kWh:Q"],
        )
        .properties(height=360)
    )
    st.altair_chart(line_chart, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

    # Lower row: feature importance + efficiency distribution
    lc1, lc2 = st.columns(2)

    with lc1:
        st.markdown("<div class='card'>", unsafe_allow_html=True)
        st.markdown("#### Model Feature Importance")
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
        feat_chart = (
            alt.Chart(feat_data)
            .mark_bar()
            .encode(
                x="Importance:Q",
                y=alt.Y("Factor:N", sort="-x"),
                color="Factor:N",
                tooltip=["Factor", "Importance"],
            )
            .properties(height=260)
        )
        st.altair_chart(feat_chart, width="stretch")
        st.markdown("</div>", unsafe_allow_html=True)

    with lc2:
        st.markdown("<div class='card'>", unsafe_allow_html=True)
        st.markdown("#### Efficiency Distribution")
        st.caption("Hourly efficiency scores over the selected window (simulated).")

        eff_scores = 60 + 25 * np.random.rand(hours_window)
        eff_df = pd.DataFrame({"Index": range(hours_window), "Efficiency": eff_scores})

        eff_chart = (
            alt.Chart(eff_df)
            .mark_bar()
            .encode(
                x="Index:Q",
                y="Efficiency:Q",
                tooltip=["Index:Q", "Efficiency:Q"],
            )
            .properties(height=260)
        )
        st.altair_chart(eff_chart, width="stretch")
        st.markdown("</div>", unsafe_allow_html=True)

# ============================================================
#  SETTINGS PAGE
# ============================================================
else:  # Settings
    st.title("Settings")
    st.caption("Configure your building profile and notification preferences.")

    # Notifications card
    st.markdown("<div class='card'>", unsafe_allow_html=True)
    st.markdown("#### Notifications")
    st.caption("Manage how you receive alerts and recommendations.")

    col_n1, col_n2 = st.columns(2)
    with col_n1:
        high_alerts = st.toggle("High Energy Alerts", value=True)
        weekly_reports = st.toggle("Weekly Reports", value=True)
    with col_n2:
        smart_integration = st.toggle("Smart Device Integration", value=False)

    st.markdown("</div>", unsafe_allow_html=True)

    # Data Management card
    st.markdown("<div class='card'>", unsafe_allow_html=True)
    st.markdown("#### Data Management")
    st.caption("Export your simulated data or reset the learning model.")

    # Dummy data for export
    export_df = generate_history(24 * 7, 200)
    csv_data = export_df.to_csv(index=False).encode("utf-8")

    st.download_button(
        "📥 Export Historical Data (CSV)",
        data=csv_data,
        file_name="ecosense_history.csv",
        mime="text/csv",
    )

    reset = st.button("🧨 Reset Learning Model", type="secondary")
    if reset:
        st.warning("Model reset requested (simulation only, no real model persisted).")

    st.markdown("</div>", unsafe_allow_html=True)
