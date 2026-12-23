# Zippto Night Owl 🌙
### Night Delivery Business Performance Analysis

A data analytics project focused on evaluating the business performance, customer behaviour, delivery operations, and unit economics of a night delivery business.

## Project Overview
Zippto Night Owl analyzes food delivery operations across four cities to understand whether night-time delivery is financially sustainable and whether free delivery promotions improve customer ordering behaviour.

## Tools & Technologies
- Python (Pandas, NumPy)
- SQL (DuckDB)
- Streamlit
- Data Visualization
- Statistical Analysis

## Key Analysis
- Data cleaning and validation
- City-wise business performance
- Night vs Day delivery comparison
- Revenue and contribution analysis
- Customer repeat behaviour
- Refund and delivery performance
- Free delivery experiment analysis

## Key Findings
- Total delivered orders: 316,981
- Total GMV: ₹179.63 million
- Average Order Value: ₹566.69
- Night contribution per order: -₹25.62
- Night on-time delivery rate: 80.31%
- Free delivery experiment showed a 14.85% lift in night orders per user.

## Business Recommendation
The analysis suggests that blanket expansion of free night delivery may not be financially sustainable. A targeted pilot with improved unit economics is recommended.

## Project Structure
```text
Zippto_Night_Owl/
├── dashboard/
│   ├── app.py
│   └── sql/
├── data/
│   ├── raw/
│   └── processed/
├── src/
└── README.md
```

## Run the Dashboard
Install dependencies:

```bash
pip install pandas numpy streamlit duckdb
```

Run:

```bash
python -m streamlit run dashboard/app.py
```

---
**Project:** Zippto Night Owl  
**Focus:** Business Analytics | SQL | Python | Data Visualization