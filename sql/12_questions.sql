-- Zippto Night Owl: All 12 Business Questions (DuckDB SQL)

-- Q1: Total cleaned delivered orders across all 16 weeks
        SELECT COUNT(*) AS delivered_orders_all_16_weeks
        FROM delivered_orders;

-- Q2: Net GMV (GMV minus refunds) by city since launch, ranked
        SELECT
            ROW_NUMBER() OVER (ORDER BY SUM(net_gmv) DESC) AS rank,
            city,
            COUNT(*) AS delivered_orders,
            ROUND(SUM(gmv), 2) AS gross_gmv_inr,
            ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
            ROUND(SUM(net_gmv), 2) AS net_gmv_inr
        FROM delivered_orders
        WHERE since_launch = TRUE
        GROUP BY city
        ORDER BY net_gmv_inr DESC;

-- Q3: Share of orders since launch that are night orders (%)
        SELECT
            SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
            COUNT(*) AS total_orders_since_launch,
            ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct
        FROM delivered_orders
        WHERE since_launch = TRUE;

-- Q4: Average order value (GMV) of night and day orders since launch
        SELECT
            CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period,
            COUNT(*) AS orders,
            ROUND(AVG(gmv), 2) AS avg_order_value_inr
        FROM delivered_orders
        WHERE since_launch = TRUE
        GROUP BY 1
        ORDER BY 1 DESC;

-- Q5: On-time % (delivered_minutes <= promised_minutes) since launch
        SELECT
            CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period,
            ROUND(100.0 * AVG(CASE WHEN on_time THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct
        FROM delivered_orders
        WHERE since_launch = TRUE
        GROUP BY 1
        ORDER BY 1 DESC;

-- Q6: Contribution margin per order (Night vs Day) since launch,
        -- including ALL night-enabled store-nights (even if 0 orders occurred)
        WITH launch_dates AS (
            SELECT CAST(dt AS DATE) AS dt
            FROM range(DATE '2026-09-28', DATE '2026-11-23', INTERVAL 1 DAY) AS t(dt)
        ),
        night_store_cost AS (
            SELECT
                COUNT(*) AS total_store_nights,
                COUNT(*) * 2300.0 AS total_night_store_cost_inr
            FROM stores s
            CROSS JOIN launch_dates ld
            WHERE s.night_enabled = TRUE
        ),
        period_agg AS (
            SELECT
                CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period,
                COUNT(*) AS orders,
                SUM(cm_variable) AS total_cm_variable
            FROM delivered_orders
            WHERE since_launch = TRUE
            GROUP BY 1
        )
        SELECT
            p.period,
            p.orders,
            ROUND(p.total_cm_variable / p.orders, 2) AS cm_before_store_cost_inr,
            ROUND(CASE WHEN p.period = 'Night' THEN n.total_night_store_cost_inr / p.orders ELSE 0.0 END, 2) AS night_store_cost_per_order_inr,
            ROUND(
                (p.total_cm_variable - CASE WHEN p.period = 'Night' THEN n.total_night_store_cost_inr ELSE 0.0 END) / p.orders,
                2
            ) AS contribution_margin_per_order_inr
        FROM period_agg p
        CROSS JOIN night_store_cost n
        ORDER BY p.period DESC;

-- Q7: Contribution margin per night order by city (most negative first)
        WITH launch_dates AS (
            SELECT CAST(dt AS DATE) AS dt
            FROM range(DATE '2026-09-28', DATE '2026-11-23', INTERVAL 1 DAY) AS t(dt)
        ),
        city_store_cost AS (
            SELECT s.city, COUNT(*) * 2300.0 AS total_store_cost_inr
            FROM stores s
            CROSS JOIN launch_dates ld
            WHERE s.night_enabled = TRUE
            GROUP BY s.city
        ),
        city_night AS (
            SELECT
                city,
                COUNT(*) AS night_orders,
                SUM(cm_variable) AS total_cm_variable
            FROM delivered_orders
            WHERE since_launch = TRUE AND is_night = TRUE
            GROUP BY city
        )
        SELECT
            cn.city,
            cn.night_orders,
            ROUND(cn.total_cm_variable / cn.night_orders, 2) AS cm_variable_per_order_inr,
            ROUND(cs.total_store_cost_inr / cn.night_orders, 2) AS store_cost_per_order_inr,
            ROUND((cn.total_cm_variable - cs.total_store_cost_inr) / cn.night_orders, 2) AS contribution_margin_per_night_order_inr
        FROM city_night cn
        JOIN city_store_cost cs ON cn.city = cs.city
        ORDER BY contribution_margin_per_night_order_inr ASC;

-- Q8: Night repeat rate (% of night customers with >= 2 night orders since launch)
        WITH cust_night AS (
            SELECT customer_id, COUNT(*) AS night_orders
            FROM delivered_orders
            WHERE since_launch = TRUE AND is_night = TRUE
            GROUP BY customer_id
        )
        SELECT
            COUNT(*) AS unique_night_customers,
            SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
            ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
        FROM cust_night;

-- Q9: Refund rate (refunded GMV as % of GMV) for night and day since launch
        SELECT
            CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period,
            ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
            ROUND(SUM(gmv), 2) AS gross_gmv_inr,
            ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_pct
        FROM delivered_orders
        WHERE since_launch = TRUE
        GROUP BY 1
        ORDER BY 1 DESC;

-- Q10: Duplicate order rows removed from raw_orders
        SELECT
            COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_rows_removed
        FROM raw_orders;

-- Q11: Raw rows with timestamps stamped in UTC ('Z' suffix)
        SELECT
            COUNT(*) AS raw_utc_timestamp_rows
        FROM raw_orders
        WHERE created_at LIKE '%Z';

-- Q12: Experiment — night orders per assigned user (Free Delivery vs Control) & % lift
        WITH user_night AS (
            SELECT
                ea.experiment_group,
                ea.customer_id,
                COUNT(d.order_id) AS night_orders
            FROM experiment_assignment ea
            LEFT JOIN delivered_orders d
                ON ea.customer_id = d.customer_id
                AND d.since_launch = TRUE
                AND d.is_night = TRUE
            GROUP BY ea.experiment_group, ea.customer_id
        ),
        grp AS (
            SELECT
                experiment_group,
                COUNT(*) AS assigned_users,
                SUM(night_orders) AS total_night_orders,
                AVG(night_orders) AS night_orders_per_user
            FROM user_night
            GROUP BY experiment_group
        )
        SELECT
            experiment_group,
            assigned_users,
            total_night_orders,
            ROUND(night_orders_per_user, 4) AS night_orders_per_user,
            ROUND(
                100.0 * (
                    night_orders_per_user
                    - MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END) OVER ()
                ) / MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END) OVER (),
                2
            ) AS lift_vs_control_pct
        FROM grp
        ORDER BY experiment_group DESC;
