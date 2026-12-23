-- Connect SQL with project data
CREATE OR REPLACE VIEW delivered_orders AS
SELECT *
FROM read_csv_auto(
    'data/processed/delivered_orders.csv',
    header = true
);
-- ZIPPTО NIGHT OWL
-- Business Performance Analysis
-- All timestamps in IST

-- Q1. Total delivered orders
SELECT
    COUNT(*) AS total_delivered_orders
FROM delivered_orders;

-- Q2. Total GMV
SELECT
    ROUND(SUM(gmv), 2) AS total_gmv
FROM delivered_orders;

-- Q3. Average Order Value
SELECT
    ROUND(AVG(gmv), 2) AS average_order_value
FROM delivered_orders;

-- Q4. City-wise delivered orders
SELECT
    city,
    COUNT(*) AS delivered_orders
FROM delivered_orders
GROUP BY city
ORDER BY delivered_orders DESC;

-- Q5. Day vs Night performance
SELECT
    CASE
        WHEN EXTRACT(HOUR FROM created_at_ist) < 4
        THEN 'Night'
        ELSE 'Day'
    END AS period,
    COUNT(*) AS delivered_orders,
    ROUND(AVG(gmv), 2) AS average_order_value
FROM delivered_orders
GROUP BY period;
-- Q6. On-Time Delivery Rate
SELECT
    ROUND(
        100.0 * SUM(
            CASE
                WHEN delivered_minutes <= promised_minutes THEN 1
                ELSE 0
            END
        ) / COUNT(*), 2
    ) AS on_time_delivery_percentage
FROM delivered_orders;


-- Q7. City-wise Average Order Value
SELECT
    city,
    ROUND(AVG(gmv), 2) AS average_order_value
FROM delivered_orders
GROUP BY city
ORDER BY average_order_value DESC;


-- Q8. Night vs Day Order Share
SELECT
    CASE
        WHEN EXTRACT(HOUR FROM created_at_ist) < 4
        THEN 'Night'
        ELSE 'Day'
    END AS period,
    ROUND(
        100.0 * COUNT(*) / (SELECT COUNT(*) FROM delivered_orders), 2
    ) AS order_share_percentage
FROM delivered_orders
GROUP BY period;


-- Q9. Total Discount Given
SELECT
    ROUND(SUM(discount), 2) AS total_discount
FROM delivered_orders;


-- Q10. City-wise On-Time Delivery
SELECT
    city,
    ROUND(
        100.0 * AVG(
            CASE
                WHEN delivered_minutes <= promised_minutes THEN 1.0
                ELSE 0.0
            END
        ), 2
    ) AS on_time_percentage
FROM delivered_orders
GROUP BY city
ORDER BY on_time_percentage DESC;