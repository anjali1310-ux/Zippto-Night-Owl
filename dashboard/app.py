
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

# -------------------------------------------------
# PAGE CONFIGURATION
# -------------------------------------------------
st.set_page_config(
    page_title="Zippto Night Owl | Business Dashboard",
    page_icon="🌙",
    layout="wide"
)

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

st.title("🌙 Zippto Night Owl")
st.subheader("Night Delivery Business Performance Dashboard")
st.caption("Business analysis | August–November 2026 | All timestamps in IST")

# -------------------------------------------------
# LOAD DATA
# -------------------------------------------------

@st.cache_data
def load_data():
    orders = pd.read_csv(DATA_DIR / "processed" / "delivered_orders.csv")
    refunds = pd.read_csv(DATA_DIR / "processed" / "refunds.csv")
    stores = pd.read_csv(DATA_DIR / "raw" / "stores.csv")
    customers = pd.read_csv(DATA_DIR / "raw" / "customers.csv")
    experiment = pd.read_csv(DATA_DIR / "raw" / "experiment_assignment.csv")
    rider_costs = pd.read_csv(DATA_DIR / "raw" / "cost_rider_by_hour.csv")

    with open(DATA_DIR / "raw" / "cost_sheet.json", "r") as f:
        costs = json.load(f)

    orders["created_at_ist"] = pd.to_datetime(orders["created_at_ist"])
    orders["date"] = orders["created_at_ist"].dt.date
    orders["hour"] = orders["created_at_ist"].dt.hour
    orders["week"] = orders["created_at_ist"].dt.to_period("W").astype(str)

    orders["period"] = orders["hour"].apply(
        lambda x: "Night" if 0 <= x < 4 else "Day"
    )

    orders["on_time"] = (
        orders["delivered_minutes"] <= orders["promised_minutes"]
    )

    orders = orders.merge(
        rider_costs,
        on="hour",
        how="left"
    )

    orders["rider_cost_per_order"] = (
        orders["rider_cost_per_order"].fillna(0)
    )

    # Map refunds to original delivered orders
    refunds["original_order_id"] = refunds["order_id"].str.replace(
        "-R", "", regex=False
    )

    refund_by_order = refunds.groupby("original_order_id")["gmv"].sum()

    orders["refund_gmv"] = (
        orders["order_id"].map(refund_by_order).fillna(0)
    )

    # Calculate net revenue after refunds
    orders["net_revenue"] = (
        (orders["gmv"] - orders["discount"] + orders["refund_gmv"])
        * costs["gross_margin_on_goods"]
        + orders["delivery_fee"]
    )

    orders["variable_contribution"] = (
        orders["net_revenue"]
        - orders["rider_cost_per_order"]
        - costs["packaging_cost_per_order"]
    )

    orders = orders.merge(
        experiment[["customer_id", "experiment_group"]],
        on="customer_id",
        how="left"
    )

    return orders, stores, customers, experiment, costs



try:
    orders, stores, customers, experiment, costs = load_data()
except Exception as e:
    st.error(f"Unable to load data: {e}")
    st.stop()

# -------------------------------------------------
# SIDEBAR FILTERS
# -------------------------------------------------
st.sidebar.header("Dashboard Filters")

cities = sorted(orders["city"].dropna().unique())

selected_cities = st.sidebar.multiselect(
    "Select City",
    cities,
    default=cities
)

periods = ["Night", "Day"]

selected_periods = st.sidebar.multiselect(
    "Select Period",
    periods,
    default=periods
)

min_date = orders["date"].min()
max_date = orders["date"].max()

date_range = st.sidebar.date_input(
    "Select Date Range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

groups = sorted(
    orders["experiment_group"].dropna().unique()
)

selected_groups = st.sidebar.multiselect(
    "Experiment Group",
    groups,
    default=groups
)

# -------------------------------------------------
# APPLY FILTERS
# -------------------------------------------------
filtered = orders[
    orders["city"].isin(selected_cities)
    & orders["period"].isin(selected_periods)
    & orders["experiment_group"].isin(selected_groups)
].copy()

if len(date_range) == 2:
    start_date, end_date = date_range
    filtered = filtered[
        (filtered["date"] >= start_date)
        & (filtered["date"] <= end_date)
    ]

if filtered.empty:
    st.warning("No orders available for the selected filters.")
    st.stop()

# -------------------------------------------------
# NIGHT STORE COST - CORRECTED ALLOCATION
# -------------------------------------------------
launch_date = pd.Timestamp("2026-09-28").date()

# Get selected date range
if len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date, end_date = min_date, max_date

# Store costs apply only from launch date onwards
cost_start = max(start_date, launch_date)

if cost_start <= end_date:
    calendar_nights = pd.date_range(
        start=cost_start,
        end=end_date,
        freq="D"
    ).date
else:
    calendar_nights = []

# All night-enabled stores, independent of dashboard filters
night_stores = stores[stores["night_enabled"] == True]

# Count all delivered night orders in selected dates.
# Do NOT apply city or experiment filters here.
all_night_orders = orders[
    (orders["period"] == "Night")
    & (orders["date"] >= cost_start)
    & (orders["date"] <= end_date)
].copy()

# Total fixed store cost for each city.
# This includes zero-order store-nights.
store_count_by_city = (
    night_stores.groupby("city")["store_id"].nunique()
)

city_store_cost = (
    store_count_by_city * len(calendar_nights)
    * costs["night_store_cost_per_store_per_night_inr"]
)

# Calculate all night orders per city, without experiment filters
city_night_order_counts = (
    all_night_orders.groupby("city")["order_id"].count()
)

# Allocate each city's full fixed store cost across
# all night orders in that city.
city_cost_per_order = (
    city_store_cost / city_night_order_counts
).replace([float("inf"), -float("inf")], 0).fillna(0)

# Apply the same allocation to filtered dashboard orders
filtered["store_cost_allocated"] = 0.0

night_mask = (
    (filtered["period"] == "Night")
    & (filtered["date"] >= cost_start)
    & (filtered["date"] <= end_date)
)

filtered.loc[night_mask, "store_cost_allocated"] = (
    filtered.loc[night_mask, "city"]
    .map(city_cost_per_order)
    .fillna(0)
)

filtered["contribution"] = (
    filtered["variable_contribution"]
    - filtered["store_cost_allocated"]
)

# -------------------------------------------------
# KPI CARDS
# -------------------------------------------------
st.header("📊 Business Overview")

total_orders = len(filtered)
total_gmv = filtered["gmv"].sum()
aov = filtered["gmv"].mean()
avg_margin = filtered["contribution"].mean()
on_time_rate = filtered["on_time"].mean() * 100

customers_count = filtered["customer_id"].nunique()

repeat_customers = (
    filtered.groupby("customer_id")
    .size()
    .loc[lambda x: x >= 2]
    .count()
)

repeat_rate = (
    repeat_customers / customers_count * 100
    if customers_count else 0
)

c1, c2, c3 = st.columns(3)
c1.metric("Delivered Orders", f"{total_orders:,}")
c2.metric("GMV", f"₹{total_gmv:,.0f}")
c3.metric("Average Order Value", f"₹{aov:,.2f}")

c4, c5, c6 = st.columns(3)
c4.metric("Contribution / Order", f"₹{avg_margin:,.2f}")
c5.metric("On-Time Delivery", f"{on_time_rate:.2f}%")
c6.metric("Repeat Customer Rate", f"{repeat_rate:.2f}%")

st.divider()

# -------------------------------------------------
# NIGHT VS DAY
# -------------------------------------------------
st.header("🌙 Night vs Day Performance")

period_summary = (
    filtered.groupby("period")
    .agg(
        orders=("order_id", "count"),
        gmv=("gmv", "sum"),
        aov=("gmv", "mean"),
        contribution=("contribution", "sum"),
        margin_per_order=("contribution", "mean"),
        on_time=("on_time", "mean")
    )
    .reset_index()
)

period_summary["on_time"] *= 100

left, right = st.columns(2)

with left:
    fig = px.bar(
        period_summary,
        x="period",
        y="orders",
        color="period",
        title="Delivered Orders: Night vs Day",
        text_auto=True
    )
    st.plotly_chart(fig, use_container_width=True)

with right:
    fig = px.bar(
        period_summary,
        x="period",
        y="margin_per_order",
        color="period",
        title="Contribution Margin per Order",
        text_auto=".2f"
    )
    st.plotly_chart(fig, use_container_width=True)

st.dataframe(
    period_summary,
    use_container_width=True,
    hide_index=True
)

st.divider()

# -------------------------------------------------
# CITY PERFORMANCE
# -------------------------------------------------
st.header("🏙️ City-wise Performance")

city_summary = (
    filtered.groupby("city")
    .agg(
        orders=("order_id", "count"),
        gmv=("gmv", "sum"),
        contribution=("contribution", "sum"),
        margin_per_order=("contribution", "mean"),
        on_time=("on_time", "mean")
    )
    .reset_index()
)

city_summary["on_time"] *= 100

left, right = st.columns(2)

with left:
    fig = px.bar(
        city_summary,
        x="city",
        y="orders",
        color="city",
        title="Orders by City",
        text_auto=True
    )
    st.plotly_chart(fig, use_container_width=True)

with right:
    fig = px.bar(
        city_summary,
        x="city",
        y="margin_per_order",
        color="city",
        title="Contribution per Order by City",
        text_auto=".2f"
    )
    st.plotly_chart(fig, use_container_width=True)

st.dataframe(
    city_summary,
    use_container_width=True,
    hide_index=True
)

st.divider()

# -------------------------------------------------
# HOURLY PERFORMANCE
# -------------------------------------------------
st.header("⏰ Hourly Order Trends")

hourly = (
    filtered.groupby("hour")
    .agg(
        orders=("order_id", "count"),
        margin=("contribution", "mean")
    )
    .reset_index()
)

fig = px.bar(
    hourly,
    x="hour",
    y="orders",
    title="Orders by Hour (IST)",
    labels={"hour": "Hour of Day", "orders": "Orders"},
    text_auto=True
)

st.plotly_chart(fig, use_container_width=True)

st.divider()

# -------------------------------------------------
# WEEKLY TREND
# -------------------------------------------------
st.header("📈 Weekly Performance")

weekly = (
    filtered.groupby("week")
    .agg(
        orders=("order_id", "count"),
        gmv=("gmv", "sum"),
        contribution=("contribution", "sum")
    )
    .reset_index()
)

fig = px.line(
    weekly,
    x="week",
    y="orders",
    markers=True,
    title="Weekly Delivered Orders"
)

st.plotly_chart(fig, use_container_width=True)

# -------------------------------------------------
# EXPERIMENT ANALYSIS
# -------------------------------------------------
st.header("🧪 Free Delivery Experiment")

experiment_summary = (
    filtered.groupby("experiment_group")
    .agg(
        orders=("order_id", "count"),
        customers=("customer_id", "nunique"),
        gmv=("gmv", "sum"),
        aov=("gmv", "mean"),
        margin=("contribution", "mean")
    )
    .reset_index()
)

st.dataframe(
    experiment_summary,
    use_container_width=True,
    hide_index=True
)

fig = px.bar(
    experiment_summary,
    x="experiment_group",
    y="orders",
    color="experiment_group",
    title="Orders by Experiment Group",
    text_auto=True
)

st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Experiment results shown here are descriptive. "
    "Use the customer-level statistical tests in the business analysis "
    "for significance and confidence intervals."
)

# -------------------------------------------------
# DATA TABLE
# -------------------------------------------------
with st.expander("View Filtered Order Data"):
    st.dataframe(
        filtered,
        use_container_width=True,
        hide_index=True
    )

st.success("Dashboard loaded successfully.")
st.caption("Zippto Night Owl | Data Analyst Project | December 2026")
