-- =============================================================================
-- Zippto Night Owl Analytics — Reproducible PostgreSQL Analysis (Q1–Q12)
-- =============================================================================
-- Raw tables expected in schema:
--   orders(order_id, customer_id, store_id, rider_id, city, created_at,
--          source_system, status, gmv, discount, delivery_fee, promo_code,
--          promised_minutes, delivered_minutes, is_test)
--   stores(store_id, city, night_enabled)
--   customers(customer_id, city, signup_date)
--   experiment_assignment(customer_id, experiment_group, assigned_at)
--   cost_rider_by_hour(hour, rider_cost_per_order)
--
-- Cost sheet constants (from cost_sheet.json):
--   gross_margin_on_goods                    = 0.22
--   packaging_cost_per_order                 = 7.0
--   night_store_cost_per_store_per_night_inr = 2300.0
--   launch_date_ist                          = 2026-09-28 00:00:00
--   night_window_days (28 Sep – 22 Nov 2026) = 56 nights
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. DATA CLEANING PIPELINE (UTC->IST -> Dedup -> Non-Test -> Refund Netting)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW v_staged_orders AS
SELECT
    order_id,
    customer_id,
    store_id,
    rider_id,
    city AS raw_city,
    CASE LOWER(TRIM(city))
        WHEN 'bengaluru' THEN 'Bengaluru'
        WHEN 'bangalore' THEN 'Bengaluru'
        WHEN 'blr'       THEN 'Bengaluru'
        WHEN 'mumbai'    THEN 'Mumbai'
        WHEN 'bombay'    THEN 'Mumbai'
        WHEN 'gurugram'  THEN 'Gurugram'
        WHEN 'gurgaon'   THEN 'Gurugram'
        WHEN 'hyderabad' THEN 'Hyderabad'
        WHEN 'hyd'       THEN 'Hyderabad'
        ELSE TRIM(city)
    END AS city_clean,
    (RIGHT(TRIM(created_at), 1) = 'Z') AS is_raw_utc,
    CASE
        WHEN RIGHT(TRIM(created_at), 1) = 'Z'
            THEN REPLACE(REPLACE(TRIM(created_at), 'T', ' '), 'Z', '')::TIMESTAMP
                 + INTERVAL '5 hours 30 minutes'
        ELSE REPLACE(TRIM(created_at), 'T', ' ')::TIMESTAMP
    END AS created_at_ist,
    source_system,
    status,
    gmv::NUMERIC,
    discount::NUMERIC,
    delivery_fee::NUMERIC,
    promo_code,
    promised_minutes::INT,
    delivered_minutes::NUMERIC,
    is_test
FROM orders;

-- Deduplicate on order_id (keeping first staged row) and drop test accounts/rows
CREATE OR REPLACE VIEW v_valid_orders AS
WITH deduped AS (
    SELECT
        *,
        ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY created_at_ist, raw_city) AS rn
    FROM v_staged_orders
)
SELECT *
FROM deduped
WHERE rn = 1
  AND LOWER(COALESCE(is_test::TEXT, 'false')) <> 'true'
  AND customer_id <> 'C_TEST_QA';

-- Net '-R' refund rows onto their parent DELIVERED orders
CREATE OR REPLACE VIEW v_clean_delivered_orders AS
WITH refund_agg AS (
    SELECT
        SPLIT_PART(order_id, '-R', 1) AS parent_order_id,
        -SUM(gmv) AS refund_amount
    FROM v_valid_orders
    WHERE status = 'REFUNDED'
    GROUP BY SPLIT_PART(order_id, '-R', 1)
)
SELECT
    o.order_id,
    o.customer_id,
    o.store_id,
    st.city,
    o.rider_id,
    o.created_at_ist,
    o.created_at_ist::DATE AS order_date,
    EXTRACT(HOUR FROM o.created_at_ist)::INT AS hour_ist,
    CASE WHEN EXTRACT(HOUR FROM o.created_at_ist) < 4 THEN 'Night' ELSE 'Day' END AS day_night,
    CASE WHEN o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
         THEN 'Since Launch' ELSE 'Pre-Launch' END AS period,
    CASE WHEN o.delivered_minutes <= o.promised_minutes THEN 1 ELSE 0 END AS on_time,
    o.gmv,
    o.discount,
    o.delivery_fee,
    COALESCE(r.refund_amount, 0)::NUMERIC AS refund_amount,
    (o.gmv - COALESCE(r.refund_amount, 0))::NUMERIC AS net_gmv,
    rc.rider_cost_per_order::NUMERIC AS rider_cost,
    (0.22 * (o.gmv - o.discount) + o.delivery_fee - rc.rider_cost_per_order - 7.0)::NUMERIC AS margin
FROM v_valid_orders o
LEFT JOIN refund_agg r
    ON o.order_id = r.parent_order_id
LEFT JOIN stores st
    ON o.store_id = st.store_id
LEFT JOIN cost_rider_by_hour rc
    ON EXTRACT(HOUR FROM o.created_at_ist)::INT = rc.hour
WHERE o.status = 'DELIVERED';

-- -----------------------------------------------------------------------------
-- 2. STANDARDIZED VIEWS `s` (Since-Launch Orders) AND `k` (Fixed Night Cost)
-- -----------------------------------------------------------------------------
-- View `s`: Cleaned delivered orders since 2026-09-28 IST with per-order margin
CREATE OR REPLACE VIEW s AS
SELECT
    order_id,
    customer_id,
    store_id,
    city,
    created_at_ist,
    order_date,
    hour_ist,
    day_night,
    on_time,
    gmv,
    discount,
    delivery_fee,
    refund_amount,
    net_gmv,
    rider_cost,
    margin
FROM v_clean_delivered_orders
WHERE created_at_ist >= TIMESTAMP '2026-09-28 00:00:00';

-- View `k`: City-level fixed night store cost (56 nights: 28 Sep – 22 Nov 2026,
--           excluding post-midnight 23 Nov refund timestamps)
CREATE OR REPLACE VIEW k AS
SELECT
    city,
    COUNT(*) AS night_enabled_stores,
    (COUNT(*) * 56 * 2300.0)::NUMERIC AS fixed_night_store_cost
FROM stores
WHERE LOWER(night_enabled::TEXT) = 'true'
GROUP BY city;


-- =============================================================================
-- 3. BUSINESS & AUDIT QUESTIONS (Q1–Q12)
-- =============================================================================

-- Q1: Delivered orders after cleaning (Expected: 316,981)
SELECT COUNT(*) AS delivered_orders_after_cleaning
FROM v_clean_delivered_orders;

-- Q2: Net GMV by city since launch, ranked
--     (Expected: Bengaluru 32,123,772 > Mumbai 29,164,027 > Gurugram 17,017,373 > Hyderabad 16,815,853)
SELECT
    city,
    ROUND(SUM(net_gmv), 2) AS net_gmv_since_launch
FROM s
GROUP BY city
ORDER BY net_gmv_since_launch DESC;

-- Q3: Night share of orders since launch (Expected: 16.89%)
SELECT
    ROUND(100.0 * SUM(CASE WHEN day_night = 'Night' THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct
FROM s;

-- Q4: AOV night vs day since launch (Expected: Night 475.08 | Day 575.30)
SELECT
    day_night,
    ROUND(AVG(gmv), 2) AS aov
FROM s
GROUP BY day_night
ORDER BY day_night DESC;

-- Q5: On-time % night vs day since launch (Expected: Night 80.31% | Day 66.58%)
SELECT
    day_night,
    ROUND(100.0 * AVG(on_time), 2) AS on_time_pct
FROM s
GROUP BY day_night
ORDER BY day_night DESC;

-- Q6: Contribution margin per order night vs day since launch
--     (Expected: Night -21.52 | Day +97.17)
WITH night_fixed AS (
    SELECT SUM(fixed_night_store_cost) AS total_night_store_cost FROM k
)
SELECT
    s.day_night,
    COUNT(*) AS orders,
    ROUND(
        (SUM(s.margin) - CASE WHEN s.day_night = 'Night' THEN nf.total_night_store_cost ELSE 0 END)
        / COUNT(*),
        2
    ) AS cm_per_order
FROM s
CROSS JOIN night_fixed nf
GROUP BY s.day_night, nf.total_night_store_cost
ORDER BY s.day_night DESC;

-- Q7: Most negative city per night order (Expected: Hyderabad -52.14, followed by Gurugram -50.65)
SELECT
    s.city,
    COUNT(*) AS night_orders,
    ROUND((SUM(s.margin) - k.fixed_night_store_cost) / COUNT(*), 2) AS night_cm_per_order
FROM s
JOIN k ON s.city = k.city
WHERE s.day_night = 'Night'
GROUP BY s.city, k.fixed_night_store_cost
ORDER BY night_cm_per_order ASC;

-- Q8: Night repeat rate since launch (customers with >= 2 night orders / >= 1 night order; Expected: 85.72%)
WITH cust_night AS (
    SELECT customer_id, COUNT(*) AS n_orders
    FROM s
    WHERE day_night = 'Night'
    GROUP BY customer_id
)
SELECT
    ROUND(100.0 * SUM(CASE WHEN n_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
FROM cust_night;

-- Q9: Refund rate night vs day since launch (Expected: Night 2.72% | Day 1.81%)
SELECT
    day_night,
    ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_pct
FROM s
GROUP BY day_night
ORDER BY day_night DESC;

-- Q10: Duplicate rows removed (Expected: 3,702)
SELECT
    (SELECT COUNT(*) FROM v_staged_orders)
    - (SELECT COUNT(DISTINCT order_id) FROM v_staged_orders) AS duplicate_rows_removed;

-- Q11: Raw UTC timestamp rows converted to IST (Expected: 102,224)
SELECT COUNT(*) AS raw_utc_rows
FROM v_staged_orders
WHERE is_raw_utc;

-- Q12: Night orders per assigned user: free_delivery vs control, and lift %
--      (Expected: Free 0.7467 | Control 0.6501 | Lift 14.85% / 14.86%)
WITH assigned AS (
    SELECT experiment_group, COUNT(DISTINCT customer_id) AS assigned_users
    FROM experiment_assignment
    GROUP BY experiment_group
),
night_ord AS (
    SELECT ea.experiment_group, COUNT(*) AS night_orders
    FROM s
    JOIN experiment_assignment ea ON s.customer_id = ea.customer_id
    WHERE s.day_night = 'Night'
    GROUP BY ea.experiment_group
),
grp_metrics AS (
    SELECT
        a.experiment_group,
        a.assigned_users,
        COALESCE(n.night_orders, 0) AS night_orders,
        COALESCE(n.night_orders, 0)::NUMERIC / a.assigned_users AS orders_per_user
    FROM assigned a
    LEFT JOIN night_ord n ON a.experiment_group = n.experiment_group
)
SELECT
    MAX(CASE WHEN experiment_group = 'free_delivery' THEN ROUND(orders_per_user, 4) END) AS free_orders_per_user,
    MAX(CASE WHEN experiment_group = 'control'       THEN ROUND(orders_per_user, 4) END) AS control_orders_per_user,
    ROUND(
        100.0 * (
            MAX(CASE WHEN experiment_group = 'free_delivery' THEN orders_per_user END)
            / MAX(CASE WHEN experiment_group = 'control' THEN orders_per_user END)
            - 1.0
        ),
        2
    ) AS lift_pct
FROM grp_metrics;
