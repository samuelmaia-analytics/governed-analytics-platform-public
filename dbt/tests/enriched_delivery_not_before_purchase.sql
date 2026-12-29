select order_id
from {{ ref('fact_orders_enriched') }}
where order_delivered_customer_date < order_purchase_timestamp
