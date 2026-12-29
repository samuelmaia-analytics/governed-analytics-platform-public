-- Neither the dates nor the durations may allow the exact time to be recalculated.
select order_id
from {{ ref('fact_orders_dashboard') }}
where order_purchase_timestamp <> date_trunc('day', order_purchase_timestamp)
    or order_delivered_customer_date <> date_trunc('day', order_delivered_customer_date)
    or order_estimated_delivery_date <> date_trunc('day', order_estimated_delivery_date)
    or delivery_time_days
        is distinct from date_diff('day', order_purchase_timestamp, order_delivered_customer_date)
    or estimated_delay_days
        is distinct from date_diff('day', order_estimated_delivery_date, order_delivered_customer_date)
    or seller_dispatch_time_days <> floor(seller_dispatch_time_days)
    or carrier_delivery_time_days <> floor(carrier_delivery_time_days)
