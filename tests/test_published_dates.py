from __future__ import annotations

import pandas as pd
import pytest

from src.analytics.olist.transformations import (
    derive_columns,
    remove_obvious_inconsistencies,
)
from src.export_power_bi import build_fact_sales
from src.publish_components.dates import (
    DURATION_ENDPOINTS,
    PUBLISHED_DATE_COLUMNS,
    remove_time_of_day,
)
from src.publish_dashboard import build_published_dashboard_table
from src.semantic_layer import build_seller_slice


def _source() -> pd.DataFrame:
    """One customer buying twice on a day; the second order arrives on the estimated day."""
    frame = pd.DataFrame(
        {
            "order_id": ["a", "b", "c"],
            "order_item_id": [1, 1, 1],
            "customer_id": ["k1", "k2", "k3"],
            "customer_unique_id": ["k", "k", "z"],
            "product_id": ["p"] * 3,
            "seller_id": ["s", "s", "t"],
            "order_status": ["delivered", "delivered", "shipped"],
            "order_purchase_timestamp": pd.to_datetime(
                ["2018-01-01 08:15:10", "2018-01-01 22:40:05", "2018-01-02 09:00:01"]
            ),
            "order_approved_at": pd.to_datetime(
                ["2018-01-01 09:00:00", "2018-01-01 23:50:00", "2018-01-02 10:00:00"]
            ),
            "order_delivered_carrier_date": pd.to_datetime(
                ["2018-01-02 07:00:00", "2018-01-02 00:10:00", None]
            ),
            "order_delivered_customer_date": pd.to_datetime(
                ["2018-01-04 06:00:00", "2018-01-05 14:00:00", None]
            ),
            "order_estimated_delivery_date": pd.to_datetime(["2018-01-05"] * 3),
            "customer_order_sequence": [1, 2, 1],
            "is_delayed": [False, True, False],
            "price": [10.0, 20.0, 30.0],
            "freight_value": [1.0, 2.0, 3.0],
            "total_item_value": [11.0, 22.0, 33.0],
            "payment_type_mode": ["boleto"] * 3,
            "review_score_mean": [5.0, 4.0, None],
            "customer_state": ["SP"] * 3,
            "seller_state": ["SP"] * 3,
        }
    )
    frame["order_date"] = frame["order_purchase_timestamp"].dt.normalize()
    for column, (start, end) in DURATION_ENDPOINTS.items():
        frame[column] = (frame[end] - frame[start]).dt.total_seconds() / 86400
    return frame


def _power_bi_fact(source: pd.DataFrame) -> pd.DataFrame:
    payment = pd.DataFrame({"payment_type": ["boleto"], "payment_key": [1]})
    status = pd.DataFrame(
        {"order_status": ["delivered", "shipped"], "order_status_key": [1, 2]}
    )
    return build_fact_sales(source, payment, status)


@pytest.mark.parametrize("release", [build_published_dashboard_table, _power_bi_fact])
def test_released_data_does_not_allow_the_time_to_be_recalculated(release) -> None:
    released = release(_source())

    for column in PUBLISHED_DATE_COLUMNS:
        dates = released[column].dropna()
        assert pd.api.types.is_datetime64_any_dtype(dates)
        assert dates.eq(dates.dt.normalize()).all(), column
    for column in set(DURATION_ENDPOINTS) & set(released.columns):
        days = released[column].dropna()
        assert days.eq(days.round()).all(), column


def test_durations_are_calendar_day_differences_and_keep_missing_values() -> None:
    result = remove_time_of_day(_source())

    assert result["delivery_time_days"].tolist()[:2] == [3.0, 4.0]
    assert result["seller_dispatch_time_days"].tolist()[:2] == [1.0, 1.0]
    assert result["carrier_delivery_time_days"].tolist()[:2] == [2.0, 3.0]
    assert result["estimated_delay_days"].tolist()[:2] == [-1.0, 0.0]
    assert result.loc[2, list(DURATION_ENDPOINTS)].isna().all()


def test_seller_average_uses_whole_days_and_every_order_of_the_seller() -> None:
    source = _source()
    source.loc[2, "seller_id"] = "s"
    # Delivered two days before the purchase: removed later, but still in the average.
    source.loc[2, "order_delivered_customer_date"] = pd.Timestamp("2017-12-31 20:00:00")

    internal = remove_obvious_inconsistencies(derive_columns(source))
    published = build_published_dashboard_table(internal)

    assert len(published) == 2
    assert published["seller_avg_delivery_days"].tolist() == pytest.approx([5 / 3, 5 / 3])


def test_source_keeps_the_full_timestamps() -> None:
    source = _source()
    before = source.copy(deep=True)

    remove_time_of_day(source)

    pd.testing.assert_frame_equal(source, before)


def test_delay_and_purchase_order_do_not_change_when_the_time_is_removed() -> None:
    source = _source()
    published = build_published_dashboard_table(source)
    published["seller_volume_tier"] = "long_tail"

    sellers = build_seller_slice(published, observed_delivery_only=True)

    # The second order arrived on the estimated day, after the estimated time.
    assert published["is_delayed"].tolist() == source["is_delayed"].tolist()
    assert sorted(sellers["delay_rate"].dropna()) == [0.5]
    assert published["customer_order_sequence"].tolist() == [1, 2, 1]


def test_duration_without_its_dates_stops_the_publication() -> None:
    source = _source().drop(columns="order_approved_at")

    with pytest.raises(ValueError, match="order_approved_at"):
        remove_time_of_day(source)
