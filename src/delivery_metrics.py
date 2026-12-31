"""Order-grain delivery evidence for dashboard slices and reconciliation."""

from dataclasses import dataclass

import duckdb
import pandas as pd

DELIVERY_COLUMNS = (
    "order_id",
    "order_status",
    "order_purchase_timestamp",
    "order_delivered_customer_date",
    "order_estimated_delivery_date",
    "is_delayed",
)

# Published dates have no time, so `is_delayed`, computed from the full timestamps,
# decides deliveries made on the estimated day.
DELIVERY_STATES = """
    with dated_orders as (
        select order_id, order_status,
            try_cast(order_purchase_timestamp as timestamp) as purchased_at,
            try_cast(order_delivered_customer_date as timestamp) as delivered_at,
            try_cast(order_estimated_delivery_date as timestamp) as estimated_at,
            try_cast(is_delayed as boolean) as is_delayed
        from {source}
        where order_id is not null
    )
    select distinct order_id,
        case
            when order_status is distinct from 'delivered' then 'not_delivered'
            when purchased_at is null or delivered_at is null or estimated_at is null
                or is_delayed is null then 'missing_dates'
            when delivered_at < purchased_at or estimated_at::date < purchased_at::date then 'invalid_dates'
            when is_delayed and delivered_at::date < estimated_at::date then 'invalid_dates'
            when not is_delayed and delivered_at::date > estimated_at::date then 'invalid_dates'
            when is_delayed then 'late'
            else 'on_time'
        end as delivery_state
    from dated_orders
"""


@dataclass(frozen=True)
class DeliverySummary:
    evaluable: int
    late: int
    excluded: int

    @property
    def rate(self) -> float | None:
        return self.late / self.evaluable if self.evaluable else None


def summarize_deliveries(items: pd.DataFrame) -> DeliverySummary:
    """Deduplicate within the filtered order population and exclude conflicting states."""
    with duckdb.connect() as connection:
        connection.register("items", items.loc[:, list(DELIVERY_COLUMNS)])
        rows = connection.execute(
            "with states as (" + DELIVERY_STATES.format(source="items") + """),
            orders as (
                select order_id, case when count(*) = 1 then min(delivery_state) end as state
                from states group by order_id
            )
            select count(*) filter (where state in ('late', 'on_time')),
                count(*) filter (where state = 'late'),
                count(*) filter (where state is null or state not in ('late', 'on_time'))
            from orders
            """
        ).fetchall()
    return DeliverySummary(*rows[0])
