-- Same rules as src/analytics/olist and src/delivery_metrics.py, written in SQL that
-- also runs in DuckDB, where the tests compare it with the approved totals.
-- Every raw column is text, so an invalid value reaches the rules instead of failing.

CREATE OR REPLACE TABLE olist_core.orders_checked AS
SELECT source_row, order_id, customer_id, order_status,
  TRY_CAST(order_purchase_timestamp AS TIMESTAMP) AS purchased_at,
  TRY_CAST(order_delivered_customer_date AS TIMESTAMP) AS delivered_at,
  TRY_CAST(order_estimated_delivery_date AS TIMESTAMP) AS estimated_at,
  CASE
    WHEN ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY source_row) > 1 THEN 'duplicate'
    WHEN order_id IS NULL OR customer_id IS NULL THEN 'missing_required_key'
  END AS rejected_by
FROM olist_raw.orders;

CREATE OR REPLACE TABLE olist_core.customers_checked AS
SELECT source_row, customer_id, customer_state,
  CASE
    WHEN ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY source_row) > 1 THEN 'duplicate'
    WHEN customer_id IS NULL THEN 'missing_required_key'
  END AS rejected_by
FROM olist_raw.customers;

CREATE OR REPLACE TABLE olist_core.items_checked AS
WITH typed AS (
  SELECT items.source_row, items.order_id, items.order_item_id, items.product_id,
    items.seller_id, orders.customer_id, orders.order_status, orders.purchased_at,
    orders.delivered_at, orders.estimated_at,
    items.price AS price_text, items.freight_value AS freight_text,
    TRY_CAST(items.price AS DECIMAL(12, 2)) AS price,
    TRY_CAST(items.freight_value AS DECIMAL(12, 2)) AS freight
  FROM olist_raw.order_items AS items
  LEFT JOIN olist_core.orders_checked AS orders
    ON orders.order_id = items.order_id AND orders.rejected_by IS NULL
),
checked AS (
  SELECT *,
    CASE
      WHEN order_id IS NULL OR order_item_id IS NULL OR product_id IS NULL
        OR seller_id IS NULL THEN 'missing_required_key'
      -- The build does not have this rule: there, a text price stops the run.
      WHEN (price_text IS NOT NULL AND price IS NULL)
        OR (freight_text IS NOT NULL AND freight IS NULL) THEN 'invalid_number'
      WHEN COALESCE(price, 0) < 0 THEN 'negative_price'
      WHEN COALESCE(freight, 0) < 0 THEN 'negative_freight'
      WHEN purchased_at IS NULL THEN 'missing_purchase_timestamp'
      WHEN delivered_at < purchased_at THEN 'negative_delivery_duration'
    END AS broken_rule
  FROM typed
)
SELECT source_row, order_id, customer_id, order_status, purchased_at, delivered_at, estimated_at,
  COALESCE(price, 0) + COALESCE(freight, 0) AS gmv,
  CASE
    WHEN broken_rule IS NOT NULL THEN broken_rule
    -- Only valid rows compete, so a valid row never leaves because of an invalid copy.
    WHEN ROW_NUMBER() OVER (
      PARTITION BY order_id, order_item_id, product_id, seller_id, broken_rule
      ORDER BY source_row
    ) > 1 THEN 'duplicate'
  END AS rejected_by
FROM checked;

-- Points to the raw row and says why it left. It does not copy the content.
CREATE OR REPLACE TABLE olist_core.quarantine AS
SELECT 'orders' AS source, source_row, rejected_by AS rule
FROM olist_core.orders_checked WHERE rejected_by IS NOT NULL
UNION ALL
SELECT 'customers', source_row, rejected_by
FROM olist_core.customers_checked WHERE rejected_by IS NOT NULL
UNION ALL
SELECT 'order_items', source_row, rejected_by
FROM olist_core.items_checked WHERE rejected_by IS NOT NULL;

CREATE OR REPLACE TABLE olist_core.orders AS
WITH per_order AS (
  SELECT order_id, customer_id, order_status, purchased_at, delivered_at, estimated_at,
    COUNT(*) AS items, SUM(gmv) AS gmv
  FROM olist_core.items_checked
  WHERE rejected_by IS NULL
  GROUP BY order_id, customer_id, order_status, purchased_at, delivered_at, estimated_at
)
SELECT per_order.order_id, customers.customer_state AS state,
  SUBSTR(CAST(CAST(purchased_at AS DATE) AS VARCHAR), 1, 7) AS month,
  CASE
    WHEN customers.customer_state IN ('AC', 'AM', 'AP', 'PA', 'RO', 'RR', 'TO') THEN 'Norte'
    WHEN customers.customer_state IN ('AL', 'BA', 'CE', 'MA', 'PB', 'PE', 'PI', 'RN', 'SE') THEN 'Nordeste'
    WHEN customers.customer_state IN ('DF', 'GO', 'MS', 'MT') THEN 'Centro-Oeste'
    WHEN customers.customer_state IN ('ES', 'MG', 'RJ', 'SP') THEN 'Sudeste'
    WHEN customers.customer_state IN ('PR', 'RS', 'SC') THEN 'Sul'
  END AS region,
  per_order.items, per_order.gmv,
  CASE
    WHEN order_status IS DISTINCT FROM 'delivered' THEN 'not_delivered'
    WHEN delivered_at IS NULL OR estimated_at IS NULL THEN 'missing_dates'
    WHEN CAST(estimated_at AS DATE) < CAST(purchased_at AS DATE) THEN 'invalid_dates'
    WHEN delivered_at > estimated_at THEN 'late'
    ELSE 'on_time'
  END AS delivery_state
FROM per_order
LEFT JOIN olist_core.customers_checked AS customers
  ON customers.customer_id = per_order.customer_id AND customers.rejected_by IS NULL;

-- Totals only, for the complete months of the dashboard.
CREATE OR REPLACE TABLE olist_mart.monthly_region AS
SELECT month, region, COUNT(*) AS orders, SUM(items) AS items, SUM(gmv) AS gmv,
  SUM(CASE WHEN delivery_state IN ('late', 'on_time') THEN 1 ELSE 0 END) AS evaluable,
  SUM(CASE WHEN delivery_state = 'late' THEN 1 ELSE 0 END) AS late
FROM olist_core.orders
WHERE month BETWEEN '2017-01' AND '2018-08'
GROUP BY month, region;

CREATE OR REPLACE TABLE olist_mart.customer_state AS
SELECT state, COUNT(*) AS orders, SUM(items) AS items, SUM(gmv) AS gmv,
  SUM(CASE WHEN delivery_state IN ('late', 'on_time') THEN 1 ELSE 0 END) AS evaluable,
  SUM(CASE WHEN delivery_state = 'late' THEN 1 ELSE 0 END) AS late
FROM olist_core.orders
WHERE month BETWEEN '2017-01' AND '2018-08'
GROUP BY state;
