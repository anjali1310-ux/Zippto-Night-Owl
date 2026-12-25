-- ZIPPTO NIGHT OWL: Answers to the 12 required business questions
-- DuckDB SQL. Run from the project root: python dashboard/sql/run_sql.py
-- Definitions: Night = 00:00-03:59 IST; since launch = 2026-09-28 onward.

CREATE OR REPLACE VIEW delivered_orders AS
SELECT * FROM read_csv_auto('data/processed/delivered_orders.csv', header = true);

CREATE OR REPLACE VIEW refund_orders AS
SELECT * FROM read_csv_auto('data/processed/refunds.csv', header = true);

CREATE OR REPLACE VIEW raw_orders AS
SELECT * FROM read_csv_auto('data/raw/orders.csv', header = true);

CREATE OR REPLACE VIEW store_master AS
SELECT * FROM read_csv_auto('data/raw/stores.csv', header = true);

CREATE OR REPLACE VIEW rider_hour_cost AS
SELECT * FROM read_csv_auto('data/raw/cost_rider_by_hour.csv', header = true);

CREATE OR REPLACE VIEW experiment_assignment AS
SELECT * FROM read_csv_auto('data/raw/experiment_assignment.csv', header = true);

-- Refund rows use an -R suffix; map each refund back to its original order.
CREATE OR REPLACE VIEW refunds_by_order AS
SELECT
    regexp_replace(order_id, '-R$', '') AS original_order_id,
    SUM(gmv) AS refund_gmv
FROM refund_orders
GROUP BY 1;

-- Q1. How many delivered orders are there after cleaning (all 16 weeks)?
SELECT COUNT(*) AS cleaned_delivered_orders
FROM delivered_orders;

-- Q2. Net GMV (GMV plus negative refund rows) by city since launch; ranked.
SELECT
    d.city,
    ROUND(SUM(d.gmv) + COALESCE(SUM(r.refund_gmv), 0), 2) AS net_gmv,
    RANK() OVER (ORDER BY SUM(d.gmv) + COALESCE(SUM(r.refund_gmv), 0) DESC) AS city_rank
FROM delivered_orders d
LEFT JOIN refunds_by_order r ON d.order_id = r.original_order_id
WHERE CAST(d.created_at_ist AS TIMESTAMP) >= TIMESTAMP '2026-09-28 00:00:00'
GROUP BY d.city
ORDER BY net_gmv DESC;

-- Q3. Share of delivered orders since launch that are night orders.
SELECT
    ROUND(100.0 * COUNT(*) FILTER (WHERE EXTRACT(HOUR FROM CAST(created_at_ist AS TIMESTAMP)) < 4)
          / COUNT(*), 2) AS night_order_share_pct
FROM delivered_orders
WHERE CAST(created_at_ist AS TIMESTAMP) >= TIMESTAMP '2026-09-28 00:00:00';

-- Q4. GMV average order value for night and day orders since launch.
SELECT
    CASE WHEN EXTRACT(HOUR FROM CAST(created_at_ist AS TIMESTAMP)) < 4 THEN 'Night' ELSE 'Day' END AS period,
    COUNT(*) AS delivered_orders,
    ROUND(AVG(gmv), 2) AS average_order_value
FROM delivered_orders
WHERE CAST(created_at_ist AS TIMESTAMP) >= TIMESTAMP '2026-09-28 00:00:00'
GROUP BY period
ORDER BY period;

-- Q5. On-time percentage for night and day orders since launch.
SELECT
    CASE WHEN EXTRACT(HOUR FROM CAST(created_at_ist AS TIMESTAMP)) < 4 THEN 'Night' ELSE 'Day' END AS period,
    ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct
FROM delivered_orders
WHERE CAST(created_at_ist AS TIMESTAMP) >= TIMESTAMP '2026-09-28 00:00:00'
GROUP BY period
ORDER BY period;

-- Q6. Contribution margin per order since launch.
-- Includes refunds against the original order, rider cost, packaging, and ALL enabled-store nights,
-- including store-nights with zero orders (their cost remains in the total night cost).
WITH order_economics AS (
    SELECT
        d.order_id,
        CASE WHEN EXTRACT(HOUR FROM CAST(d.created_at_ist AS TIMESTAMP)) < 4 THEN 'Night' ELSE 'Day' END AS period,
        0.22 * (d.gmv - d.discount + COALESCE(r.refund_gmv, 0)) + d.delivery_fee
          - c.rider_cost_per_order - 7.0 AS variable_contribution
    FROM delivered_orders d
    LEFT JOIN refunds_by_order r ON d.order_id = r.original_order_id
    LEFT JOIN rider_hour_cost c ON c.hour = EXTRACT(HOUR FROM CAST(d.created_at_ist AS TIMESTAMP))
    WHERE CAST(d.created_at_ist AS TIMESTAMP) >= TIMESTAMP '2026-09-28 00:00:00'
),
night_store_cost AS (
    SELECT COUNT(*) * 2300.0 AS total_night_store_cost
    FROM store_master s
    CROSS JOIN generate_series(
        DATE '2026-09-28',
        (SELECT CAST(MAX(CAST(created_at_ist AS TIMESTAMP)) AS DATE) FROM delivered_orders),
        INTERVAL 1 DAY
    ) AS dates(night_date)
    WHERE LOWER(CAST(s.night_enabled AS VARCHAR)) IN ('true', '1', 'yes')
)
SELECT
    oe.period,
    COUNT(*) AS delivered_orders,
    ROUND((SUM(oe.variable_contribution)
        - CASE WHEN oe.period = 'Night' THEN (SELECT total_night_store_cost FROM night_store_cost) ELSE 0 END)
        / COUNT(*), 2) AS contribution_margin_per_order
FROM order_economics oe
GROUP BY oe.period
ORDER BY oe.period;

-- Q7. City with the most negative contribution margin per night order.
WITH night_orders AS (
    SELECT
        d.order_id, d.city, d.store_id,
        0.22 * (d.gmv - d.discount + COALESCE(r.refund_gmv, 0)) + d.delivery_fee
          - c.rider_cost_per_order - 7.0 AS variable_contribution
    FROM delivered_orders d
    LEFT JOIN refunds_by_order r ON d.order_id = r.original_order_id
    LEFT JOIN rider_hour_cost c ON c.hour = EXTRACT(HOUR FROM CAST(d.created_at_ist AS TIMESTAMP))
    WHERE CAST(d.created_at_ist AS TIMESTAMP) >= TIMESTAMP '2026-09-28 00:00:00'
      AND EXTRACT(HOUR FROM CAST(d.created_at_ist AS TIMESTAMP)) < 4
),
city_store_night_cost AS (
    SELECT s.city, COUNT(*) * 2300.0 AS fixed_night_cost
    FROM store_master s
    CROSS JOIN generate_series(
        DATE '2026-09-28',
        (SELECT CAST(MAX(CAST(created_at_ist AS TIMESTAMP)) AS DATE) FROM delivered_orders),
        INTERVAL 1 DAY
    ) AS dates(night_date)
    WHERE LOWER(CAST(s.night_enabled AS VARCHAR)) IN ('true', '1', 'yes')
    GROUP BY s.city
)
SELECT
    n.city,
    COUNT(*) AS night_orders,
    ROUND((SUM(n.variable_contribution) - COALESCE(MAX(sc.fixed_night_cost), 0)) / COUNT(*), 2)
        AS contribution_margin_per_night_order
FROM night_orders n
LEFT JOIN city_store_night_cost sc ON n.city = sc.city
GROUP BY n.city
ORDER BY contribution_margin_per_night_order ASC
LIMIT 1;

-- Q8. Night repeat rate among customers with at least one night order since launch.
WITH customer_night_orders AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM delivered_orders
    WHERE CAST(created_at_ist AS TIMESTAMP) >= TIMESTAMP '2026-09-28 00:00:00'
      AND EXTRACT(HOUR FROM CAST(created_at_ist AS TIMESTAMP)) < 4
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS customers_with_night_order,
    COUNT(*) FILTER (WHERE night_orders >= 2) AS repeat_night_customers,
    ROUND(100.0 * COUNT(*) FILTER (WHERE night_orders >= 2) / COUNT(*), 2) AS night_repeat_rate_pct
FROM customer_night_orders;

-- Q9. Refunded GMV as a percentage of GMV, attributed to the original order's night/day period.
WITH launch_orders AS (
    SELECT d.order_id, d.gmv,
           CASE WHEN EXTRACT(HOUR FROM CAST(d.created_at_ist AS TIMESTAMP)) < 4 THEN 'Night' ELSE 'Day' END AS period,
           COALESCE(r.refund_gmv, 0) AS refund_gmv
    FROM delivered_orders d
    LEFT JOIN refunds_by_order r ON d.order_id = r.original_order_id
    WHERE CAST(d.created_at_ist AS TIMESTAMP) >= TIMESTAMP '2026-09-28 00:00:00'
)
SELECT
    period,
    ROUND(100.0 * -SUM(refund_gmv) / NULLIF(SUM(gmv), 0), 2) AS refund_rate_pct
FROM launch_orders
GROUP BY period
ORDER BY period;

-- Q10. Duplicate order rows removed from the raw file (extra rows beyond first occurrence per order_id).
SELECT COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_rows_removed
FROM raw_orders;

-- Q11. Raw rows whose timestamp is explicitly stamped in UTC (ISO timestamp ends in Z).
SELECT COUNT(*) AS raw_rows_with_utc_timestamp
FROM read_csv(
    'data/raw/orders.csv',
    header = true,
    all_varchar = true
)
WHERE regexp_matches(created_at, 'Z$');

-- Q12. Night orders per assigned user for free-delivery and control groups, plus relative lift.
WITH per_user AS (
    SELECT
        a.customer_id,
        a.experiment_group,
        COUNT(d.order_id) AS night_orders
    FROM experiment_assignment a
    LEFT JOIN delivered_orders d
      ON a.customer_id = d.customer_id
     AND CAST(d.created_at_ist AS TIMESTAMP) >= TIMESTAMP '2026-09-28 00:00:00'
     AND EXTRACT(HOUR FROM CAST(d.created_at_ist AS TIMESTAMP)) < 4
    GROUP BY a.customer_id, a.experiment_group
),
group_averages AS (
    SELECT experiment_group, AVG(night_orders) AS night_orders_per_assigned_user
    FROM per_user
    GROUP BY experiment_group
)
SELECT
    ga.experiment_group,

    ROUND(
        ga.night_orders_per_assigned_user,
        4
    ) AS night_orders_per_assigned_user,

    ROUND(
        100.0 * (
            MAX(
                CASE
                    WHEN ga.experiment_group = 'free_delivery'
                    THEN ga.night_orders_per_assigned_user
                END
            ) OVER ()
            /
            NULLIF(
                MAX(
                    CASE
                        WHEN ga.experiment_group = 'control'
                        THEN ga.night_orders_per_assigned_user
                    END
                ) OVER (),
                0
            ) - 1
        ),
        2
    ) AS lift_pct_vs_control

FROM group_averages ga

ORDER BY ga.experiment_group;
