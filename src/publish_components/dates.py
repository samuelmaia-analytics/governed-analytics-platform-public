"""Release calendar dates and whole-day durations instead of exact times."""

from __future__ import annotations

import pandas as pd

PUBLISHED_DATE_COLUMNS = (
    "order_purchase_timestamp",
    "order_delivered_customer_date",
    "order_estimated_delivery_date",
)
# Fractional durations would allow the exact time to be recalculated.
DURATION_ENDPOINTS = {
    "delivery_time_days": (
        "order_purchase_timestamp",
        "order_delivered_customer_date",
    ),
    "seller_dispatch_time_days": ("order_approved_at", "order_delivered_carrier_date"),
    "carrier_delivery_time_days": (
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
    ),
    "estimated_delay_days": (
        "order_estimated_delivery_date",
        "order_delivered_customer_date",
    ),
}


def _calendar_day(values: pd.Series) -> pd.Series:
    return pd.to_datetime(values, errors="coerce").dt.normalize()


def remove_time_of_day(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy without times, using the same day difference as the dbt mart."""
    result = df.copy()
    for column, endpoints in DURATION_ENDPOINTS.items():
        if column not in df.columns:
            continue
        missing = [name for name in endpoints if name not in df.columns]
        if missing:
            raise ValueError(
                f"Duração `{column}` não pode ser publicada em dias inteiros sem: "
                f"{', '.join(missing)}"
            )
        start, end = endpoints
        days = (_calendar_day(df[end]) - _calendar_day(df[start])).dt.days
        result[column] = days.astype("float64")
    for column in PUBLISHED_DATE_COLUMNS:
        if column in df.columns:
            result[column] = _calendar_day(df[column])
    return result
