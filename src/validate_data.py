
import pandas as pd

df = pd.read_csv("data/processed/orders_cleaned.csv")

print("\n========== REFUND VALIDATION ==========")

refunds = df[df["status"] == "REFUNDED"].copy()
delivered = df[df["status"] == "DELIVERED"].copy()

# Refund ID example: O0306630-R
refunds["original_order_id"] = refunds["order_id"].str.replace(
    r"-R$", "", regex=True
)

delivered_ids = set(delivered["order_id"])

refunds["original_exists"] = refunds["original_order_id"].isin(
    delivered_ids
)

print("Total refund rows:", len(refunds))
print("Refunds linked to delivered orders:", refunds["original_exists"].sum())
print("Refunds without matching delivered order:", (~refunds["original_exists"]).sum())

print("\nRefund GMV:", refunds["gmv"].sum())

print("\n========== DELIVERY TIME VALIDATION ==========")

print("Delivered orders:", len(delivered))
print("Missing delivered minutes:", delivered["delivered_minutes"].isna().sum())
print("Missing promised minutes:", delivered["promised_minutes"].isna().sum())

print("\n========== STORE VALIDATION ==========")

stores = pd.read_csv("data/raw/stores.csv")

print("Total stores:", len(stores))
print("Night-enabled stores:", stores["night_enabled"].sum())
print("Stores by city:")
print(stores.groupby("city")["night_enabled"].agg(
    total_stores="count",
    night_enabled="sum"
))

print("\n========== COMPLETED ==========")
