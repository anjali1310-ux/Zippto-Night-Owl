
import pandas as pd
import os

df = pd.read_csv("data/raw/orders.csv")

print("========== DATA CLEANING STARTED ==========")
print("Raw rows:", len(df))

# Remove repeated order IDs
df = df.drop_duplicates(subset="order_id", keep="first").copy()
print("After duplicate removal:", len(df))

# Standardize city names
city_mapping = {
    "Bombay": "Mumbai",
    "mumbai": "Mumbai",
    "Bangalore": "Bengaluru",
    "bengaluru": "Bengaluru",
    "BLR": "Bengaluru",
    "Gurgaon": "Gurugram",
    "gurugram": "Gurugram",
    "hyderabad": "Hyderabad",
    "Hyd": "Hyderabad"
}

df["city"] = df["city"].str.strip().replace(city_mapping)

print("\nStandardized cities:")
print(df["city"].value_counts())

# Convert timestamps to IST
app_mask = df["source_system"] == "app"
legacy_mask = df["source_system"] == "legacy_pos"

df["created_at_ist"] = pd.NaT

df.loc[app_mask, "created_at_ist"] = pd.to_datetime(
    df.loc[app_mask, "created_at"]
)

legacy_utc = pd.to_datetime(
    df.loc[legacy_mask, "created_at"], utc=True
)

df.loc[legacy_mask, "created_at_ist"] = (
    legacy_utc.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
)

# Remove test orders
before = len(df)
df = df[df["is_test"] == False].copy()
print("\nTest orders removed:", before - len(df))

# Separate order categories
delivered = df[df["status"] == "DELIVERED"].copy()
refunds = df[df["status"] == "REFUNDED"].copy()

print("Delivered rows:", len(delivered))
print("Refund rows:", len(refunds))
print("Cancelled rows:", (df["status"] == "CANCELLED").sum())

# Save cleaned datasets
os.makedirs("data/processed", exist_ok=True)

df.to_csv("data/processed/orders_cleaned.csv", index=False)
delivered.to_csv("data/processed/delivered_orders.csv", index=False)
refunds.to_csv("data/processed/refunds.csv", index=False)

print("\nFiles saved successfully!")
print("========== CLEANING COMPLETED ==========")
