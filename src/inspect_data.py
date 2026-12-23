
import pandas as pd

df = pd.read_csv("data/processed/orders_cleaned.csv")

df["created_at_ist"] = pd.to_datetime(df["created_at_ist"])

print("\n========== DATA PERIOD ==========")
print("First order date:", df["created_at_ist"].min())
print("Last order date:", df["created_at_ist"].max())

print("\n========== LAUNCH PERIOD ==========")
launch_date = pd.Timestamp("2026-09-28")
print("Launch date:", launch_date.date())

after_launch = df[df["created_at_ist"] >= launch_date]
print("Rows since launch:", len(after_launch))
print("Last date since launch:", after_launch["created_at_ist"].max().date())

print("\n========== BUSINESS QUESTIONS ==========")

with open("data/raw/questions.md", "r", encoding="utf-8") as file:
    print(file.read())

print("\n========== COMPLETED ==========")
