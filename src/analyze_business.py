
import pandas as pd
import json

print("\n========== ZIP P T O NIGHT OWL: BUSINESS ANALYSIS ==========")

# -------------------------------------------------
# 1. LOAD CLEANED DATA AND COST FILES
# -------------------------------------------------

df = pd.read_csv("data/processed/orders_cleaned.csv")
df["created_at_ist"] = pd.to_datetime(df["created_at_ist"])

stores = pd.read_csv("data/raw/stores.csv")
rider_costs = pd.read_csv("data/raw/cost_rider_by_hour.csv")
assignments = pd.read_csv("data/raw/experiment_assignment.csv")

with open("data/raw/cost_sheet.json", "r") as f:
    cost_sheet = json.load(f)

gross_margin = cost_sheet["gross_margin_on_goods"]
packaging_cost = cost_sheet["packaging_cost_per_order"]
night_store_cost = cost_sheet["night_store_cost_per_store_per_night_inr"]

launch_date = pd.Timestamp("2026-09-28")
last_date = df["created_at_ist"].max().normalize()

# -------------------------------------------------
# 2. PREPARE DELIVERED ORDERS AND REFUNDS
# -------------------------------------------------

delivered = df[df["status"] == "DELIVERED"].copy()
refunds = df[df["status"] == "REFUNDED"].copy()

refunds["original_order_id"] = refunds["order_id"].str.replace(
    r"-R$", "", regex=True
)

refund_by_order = refunds.groupby("original_order_id")["gmv"].sum()

delivered["refund_gmv"] = (
    delivered["order_id"].map(refund_by_order).fillna(0)
)

# Only orders since launch for questions 2-9 and 12
since = delivered[
    delivered["created_at_ist"] >= launch_date
].copy()

# Night = 00:00 to before 04:00 IST
since["hour"] = since["created_at_ist"].dt.hour
since["period"] = since["hour"].apply(
    lambda h: "Night" if h < 4 else "Day"
)

since["refund_gmv"] = since["refund_gmv"].fillna(0)

# -------------------------------------------------
# 3. QUESTION 1: DELIVERED ORDERS
# -------------------------------------------------

print("\nQ1. DELIVERED ORDERS AFTER CLEANING")
print("Delivered orders:", len(delivered))

# -------------------------------------------------
# 4. QUESTION 2: NET GMV BY CITY
# -------------------------------------------------

since["net_gmv"] = since["gmv"] + since["refund_gmv"]

city_gmv = (
    since.groupby("city")
    .agg(
        delivered_gmv=("gmv", "sum"),
        refunds=("refund_gmv", "sum"),
        net_gmv=("net_gmv", "sum")
    )
    .sort_values("net_gmv", ascending=False)
)

print("\nQ2. NET GMV BY CITY")
print(city_gmv.round(2).to_string())

# -------------------------------------------------
# 5. QUESTION 3: NIGHT ORDER SHARE
# -------------------------------------------------

night = since[since["period"] == "Night"].copy()
day = since[since["period"] == "Day"].copy()

night_share = len(night) / len(since) * 100

print("\nQ3. NIGHT ORDER SHARE")
print("Total delivered orders since launch:", len(since))
print("Night delivered orders:", len(night))
print("Night share (%):", round(night_share, 2))

# -------------------------------------------------
# 6. QUESTION 4: AVERAGE ORDER VALUE
# -------------------------------------------------

night_aov = night["gmv"].mean()
day_aov = day["gmv"].mean()

print("\nQ4. AVERAGE ORDER VALUE")
print("Night AOV: Rs.", round(night_aov, 2))
print("Day AOV: Rs.", round(day_aov, 2))

# -------------------------------------------------
# 7. QUESTION 5: ON-TIME DELIVERY
# -------------------------------------------------

night_ontime = (
    night["delivered_minutes"] <= night["promised_minutes"]
).mean() * 100

day_ontime = (
    day["delivered_minutes"] <= day["promised_minutes"]
).mean() * 100

print("\nQ5. ON-TIME DELIVERY")
print("Night on-time (%):", round(night_ontime, 2))
print("Day on-time (%):", round(day_ontime, 2))

# -------------------------------------------------
# 8. QUESTION 6: CONTRIBUTION MARGIN
# -------------------------------------------------

rider_map = dict(zip(
    rider_costs["hour"],
    rider_costs["rider_cost_per_order"]
))

since["rider_cost"] = since["hour"].map(rider_map)

# Refunds reduce merchandise revenue.
# Formula: 22% of (GMV - discount + refunds) + delivery fee
since["net_revenue"] = gross_margin * (
    since["gmv"] - since["discount"] + since["refund_gmv"]
) + since["delivery_fee"]

since["variable_contribution"] = (
    since["net_revenue"]
    - since["rider_cost"]
    - packaging_cost
)

# Refresh night and day data after calculating contribution
night = since[since["period"] == "Night"].copy()
day = since[since["period"] == "Day"].copy()

# All calendar nights from launch through last data date
number_of_nights = len(pd.date_range(
    launch_date, last_date, freq="D"
))

night_stores = stores[stores["night_enabled"] == True].copy()

# Build every enabled store x every calendar night.
# This includes store-nights with ZERO orders.
calendar = pd.DataFrame({
    "night_date": pd.date_range(
        launch_date, last_date, freq="D"
    )
})

store_nights = night_stores[["store_id", "city"]].merge(
    calendar, how="cross"
)

night_order_counts = (
    night.groupby([
        "store_id",
        night["created_at_ist"].dt.normalize().rename("night_date")
    ])
    .size()
    .rename("order_count")
    .reset_index()
)

store_nights = store_nights.merge(
    night_order_counts,
    on=["store_id", "night_date"],
    how="left"
)

store_nights["order_count"] = (
    store_nights["order_count"].fillna(0).astype(int)
)

store_nights["store_cost"] = night_store_cost

total_store_cost = store_nights["store_cost"].sum()
zero_order_store_nights = (
    store_nights["order_count"] == 0
).sum()

print("\nStore-night cost validation:")
print("Calendar nights:", number_of_nights)
print("Night-enabled stores:", len(night_stores))
print("Total store-nights:", len(store_nights))
print("Zero-order store-nights:", zero_order_store_nights)
print("Total night store cost: Rs.", total_store_cost)

night_variable_total = night["variable_contribution"].sum()
day_variable_total = day["variable_contribution"].sum()

night_cm = (
    night_variable_total - total_store_cost
) / len(night)

day_cm = day_variable_total / len(day)

print("\nQ6. CONTRIBUTION MARGIN PER ORDER")
print("Night CM per order: Rs.", round(night_cm, 2))
print("Day CM per order: Rs.", round(day_cm, 2))

# -------------------------------------------------
# 9. QUESTION 7: CITY WITH LOWEST NIGHT CM
# -------------------------------------------------

city_night = (
    night.groupby("city")
    .agg(
        orders=("order_id", "count"),
        variable_contribution=("variable_contribution", "sum")
    )
)

city_fixed_cost = (
    night_stores.groupby("city")
    .size() * number_of_nights * night_store_cost
)

city_night["store_cost"] = city_fixed_cost
city_night["store_cost"] = city_night["store_cost"].fillna(0)

city_night["total_contribution"] = (
    city_night["variable_contribution"]
    - city_night["store_cost"]
)

city_night["cm_per_order"] = (
    city_night["total_contribution"] / city_night["orders"]
)

print("\nQ7. NIGHT CM BY CITY")
print(city_night.round(2).to_string())

print(
    "\nMost negative city:",
    city_night["cm_per_order"].idxmin()
)

# -------------------------------------------------
# 10. QUESTION 8: NIGHT REPEAT RATE
# -------------------------------------------------

customer_night_orders = night.groupby("customer_id").size()

customers_with_night = len(customer_night_orders)
repeat_customers = (customer_night_orders >= 2).sum()

repeat_rate = (
    repeat_customers / customers_with_night * 100
)

print("\nQ8. NIGHT REPEAT RATE")
print("Customers with night orders:", customers_with_night)
print("Customers with 2+ night orders:", repeat_customers)
print("Night repeat rate (%):", round(repeat_rate, 2))

# -------------------------------------------------
# 11. QUESTION 9: REFUND RATE
# -------------------------------------------------

night_refund_gmv = night["refund_gmv"].abs().sum()
day_refund_gmv = day["refund_gmv"].abs().sum()

night_refund_rate = night_refund_gmv / night["gmv"].sum() * 100
day_refund_rate = day_refund_gmv / day["gmv"].sum() * 100

print("\nQ9. REFUND RATE")
print("Night refund rate (%):", round(night_refund_rate, 2))
print("Day refund rate (%):", round(day_refund_rate, 2))

# -------------------------------------------------
# 12. QUESTION 10: DUPLICATE ROWS REMOVED
# -------------------------------------------------

raw = pd.read_csv("data/raw/orders.csv")

duplicates_removed = raw["order_id"].duplicated().sum()

print("\nQ10. DUPLICATE ORDER ROWS REMOVED")
print("Duplicate rows removed:", duplicates_removed)

# -------------------------------------------------
# 13. QUESTION 11: RAW UTC TIMESTAMPS
# -------------------------------------------------

utc_rows = raw["created_at"].astype(str).str.endswith("Z").sum()

print("\nQ11. RAW UTC TIMESTAMPS")
print("UTC-stamped raw rows:", utc_rows)

# -------------------------------------------------
# 14. QUESTION 12: EXPERIMENT
# -------------------------------------------------

assignments = assignments.drop_duplicates(
    subset="customer_id"
).copy()

# -------------------------------------------------
# RANDOMIZATION BALANCE CHECK
# -------------------------------------------------

import scipy.stats as stats

customer_profile = pd.read_csv(
    "data/raw/customers.csv"
)

balance = assignments.merge(
    customer_profile,
    on="customer_id",
    how="left"
)

# 1. City distribution comparison
city_table = pd.crosstab(
    balance["city"],
    balance["experiment_group"]
)

chi2, city_pvalue, dof, expected = stats.chi2_contingency(
    city_table
)

print("\nRANDOMIZATION CHECK")
print("\nCity distribution:")
print(city_table)

print("City balance p-value:", round(city_pvalue, 6))

# 2. Customer signup tenure comparison
balance["signup_date"] = pd.to_datetime(
    balance["signup_date"]
)

balance["assigned_at"] = pd.to_datetime(
    balance["assigned_at"]
)

balance["signup_tenure_days"] = (
    balance["assigned_at"] - balance["signup_date"]
).dt.days

free_tenure = balance.loc[
    balance["experiment_group"] == "free_delivery",
    "signup_tenure_days"
].dropna()

control_tenure = balance.loc[
    balance["experiment_group"] == "control",
    "signup_tenure_days"
].dropna()

tenure_test = stats.ttest_ind(
    free_tenure,
    control_tenure,
    equal_var=False
)

print("\nAverage signup tenure:")
print("Free delivery:", round(free_tenure.mean(), 2), "days")
print("Control:", round(control_tenure.mean(), 2), "days")
print("Signup tenure p-value:", tenure_test.pvalue)

print("\nBalance interpretation:")
if city_pvalue >= 0.05 and tenure_test.pvalue >= 0.05:
    print("No statistically significant imbalance detected.")
else:
    print("Potential imbalance detected. Investigate further.")


night_order_counts = (
    night.groupby("customer_id")
    .size()
    .rename("night_orders")
)

experiment = assignments.merge(
    night_order_counts,
    on="customer_id",
    how="left"
)

experiment["night_orders"] = (
    experiment["night_orders"].fillna(0)
)

experiment_summary = experiment.groupby(
    "experiment_group"
).agg(
    assigned_users=("customer_id", "nunique"),
    night_orders=("night_orders", "sum"),
    orders_per_user=("night_orders", "mean")
)

print("\nQ12. FREE DELIVERY EXPERIMENT")
print(experiment_summary.round(4).to_string())

free_rate = experiment_summary.loc[
    "free_delivery", "orders_per_user"
]

control_rate = experiment_summary.loc[
    "control", "orders_per_user"
]

lift = (free_rate / control_rate - 1) * 100

print("Free delivery lift (%):", round(lift, 2))

# -------------------------------------------------
# ADJUSTED EXPERIMENT ANALYSIS
# -------------------------------------------------

import statsmodels.formula.api as smf

# Prepare regression dataset
reg_data = balance.merge(
    night_order_counts.reset_index(),
    on="customer_id",
    how="left"
)

reg_data["night_orders"] = (
    reg_data["night_orders"].fillna(0)
)

reg_data["free_delivery_flag"] = (
    reg_data["experiment_group"] == "free_delivery"
).astype(int)

reg_data["signup_tenure_days"] = (
    reg_data["assigned_at"] - reg_data["signup_date"]
).dt.days

# Regression: adjust for city and signup tenure
model = smf.ols(
    "night_orders ~ free_delivery_flag + C(city) + signup_tenure_days",
    data=reg_data
).fit(cov_type="HC3")

effect = model.params["free_delivery_flag"]
p_value = model.pvalues["free_delivery_flag"]
ci = model.conf_int().loc["free_delivery_flag"]

print("\nADJUSTED EXPERIMENT REGRESSION")
print("Adjusted effect:", round(effect, 4))
print("Adjusted p-value:", p_value)
print(
    "Adjusted 95% confidence interval:",
    (round(ci.iloc[0], 4), round(ci.iloc[1], 4))
)

if p_value < 0.05:
    print("Adjusted result: Statistically significant")
else:
    print("Adjusted result: Not statistically significant")



# -------------------------------------------------
# NOVELTY EFFECT: WEEK-BY-WEEK EXPERIMENT TREND
# -------------------------------------------------

launch_date = pd.Timestamp("2026-09-28")

weekly_night = night.copy()

weekly_night["week_number"] = (
    (
        weekly_night["created_at_ist"] - launch_date
    ).dt.days // 7
) + 1

weekly_night = weekly_night[
    weekly_night["week_number"] >= 1
]

weekly_orders = (
    weekly_night.groupby(
        ["week_number", "customer_id"]
    )
    .size()
    .reset_index(name="night_orders")
)

weekly_orders = weekly_orders.merge(
    assignments[["customer_id", "experiment_group"]],
    on="customer_id",
    how="left"
)

weekly_summary = (
    weekly_orders.groupby(
        ["week_number", "experiment_group"]
    )["night_orders"]
    .sum()
    .reset_index()
)

# All assigned users are included in the denominator,
# including users with zero night orders.
group_sizes = (
    assignments.groupby("experiment_group")["customer_id"]
    .nunique()
)

all_weeks = range(
    1,
    int(weekly_night["week_number"].max()) + 1
)

weekly_index = pd.MultiIndex.from_product(
    [all_weeks, group_sizes.index],
    names=["week_number", "experiment_group"]
)

weekly_summary = (
    weekly_summary.set_index(
        ["week_number", "experiment_group"]
    )
    .reindex(weekly_index, fill_value=0)
    .reset_index()
)

weekly_summary["assigned_users"] = (
    weekly_summary["experiment_group"].map(group_sizes)
)

weekly_summary["orders_per_user"] = (
    weekly_summary["night_orders"]
    / weekly_summary["assigned_users"]
)

weekly_pivot = weekly_summary.pivot(
    index="week_number",
    columns="experiment_group",
    values="orders_per_user"
)

weekly_pivot["lift_percent"] = (
    weekly_pivot["free_delivery"]
    / weekly_pivot["control"] - 1
) * 100

print("\nWEEK-BY-WEEK NOVELTY ANALYSIS")
print(weekly_pivot.round(4).to_string())

weekly_pivot.to_csv(
    "data/processed/weekly_experiment_trend.csv"
)


# -------------------------------------------------
# TEST: DOES FREE DELIVERY EFFECT CHANGE OVER WEEKS?
# -------------------------------------------------

# Create a complete customer-week panel, including zero-order users
customer_week = pd.MultiIndex.from_product(
    [all_weeks, assignments["customer_id"]],
    names=["week_number", "customer_id"]
).to_frame(index=False)

customer_week = customer_week.merge(
    assignments[["customer_id", "experiment_group"]],
    on="customer_id",
    how="left"
)

customer_week = customer_week.merge(
    weekly_orders[
        ["week_number", "customer_id", "night_orders"]
    ],
    on=["week_number", "customer_id"],
    how="left"
)

customer_week["night_orders"] = (
    customer_week["night_orders"].fillna(0)
)

# Model treatment effect changes across weeks
novelty_model = smf.ols(
    "night_orders ~ C(week_number) * "
    "C(experiment_group, Treatment(reference='control'))",
    data=customer_week
).fit(
    cov_type="cluster",
    cov_kwds={"groups": customer_week["customer_id"]}
)

interaction_terms = [
    term for term in novelty_model.params.index
    if ":" in term
]

if interaction_terms:
    hypothesis = ", ".join(
        f"{term} = 0" for term in interaction_terms
    )

    interaction_test = novelty_model.wald_test(
        hypothesis,
        scalar=True
    )

    print("\nNOVELTY EFFECT SIGNIFICANCE TEST")
    print("Interaction p-value:", interaction_test.pvalue)

    if interaction_test.pvalue < 0.05:
        print("Weekly treatment effect changes significantly.")
    else:
        print("No statistically significant weekly change detected.")



# -------------------------------------------------
# EXPERIMENT STATISTICAL SIGNIFICANCE
# -------------------------------------------------

from scipy import stats
import numpy as np

free_users = experiment.loc[
    experiment["experiment_group"] == "free_delivery",
    "night_orders"
].values

control_users = experiment.loc[
    experiment["experiment_group"] == "control",
    "night_orders"
].values

# Difference in average night orders per assigned user
difference = free_users.mean() - control_users.mean()

# Welch's two-sample t-test
test_result = stats.ttest_ind(
    free_users,
    control_users,
    equal_var=False
)

# 95% confidence interval for difference
free_var = free_users.var(ddof=1)
control_var = control_users.var(ddof=1)

free_n = len(free_users)
control_n = len(control_users)

standard_error = np.sqrt(
    free_var / free_n + control_var / control_n
)

degrees_freedom = (
    (free_var / free_n + control_var / control_n) ** 2
    /
    (
        (free_var / free_n) ** 2 / (free_n - 1)
        +
        (control_var / control_n) ** 2 / (control_n - 1)
    )
)

critical_value = stats.t.ppf(
    0.975,
    degrees_freedom
)

ci_lower = difference - critical_value * standard_error
ci_upper = difference + critical_value * standard_error

print("\nEXPERIMENT SIGNIFICANCE TEST")
print("Difference in night orders per user:", round(difference, 4))
print("P-value:", test_result.pvalue)
print(
    "95% Confidence Interval:",
    (round(ci_lower, 4), round(ci_upper, 4))
)

if test_result.pvalue < 0.05:
    print("Result: Statistically significant")
else:
    print("Result: Not statistically significant")


# -------------------------------------------------
# 15. SAVE CITY ANALYSIS
# -------------------------------------------------

city_gmv.to_csv("data/processed/city_net_gmv.csv")
city_night.to_csv("data/processed/city_night_margin.csv")

print("\nAnalysis files saved successfully!")
print("\n========== BUSINESS ANALYSIS COMPLETED ==========")
