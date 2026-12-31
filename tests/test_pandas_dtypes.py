"""Text and dates must be recognized with the default types of pandas 2 and 3."""

import warnings

import pandas as pd
import pytest

from app.views.eda import _DTYPE_LABELS_PT
from src.analytics.olist.aggregations import build_reviews_agg
from src.eda import dataset_overview, top_categories
from src.preprocess import classify_columns
from src.semantic_layer import build_cohort_slice


@pytest.fixture(params=["default", "object", "string"])
def frame(request: pytest.FixtureRequest) -> pd.DataFrame:
    city = pd.Series(["Recife", None, "Recife"])
    if request.param != "default":
        city = city.astype(request.param)
    return pd.DataFrame(
        {"city": city, "sold_at": pd.to_datetime(["2018-01-02"] * 3), "price": [1.5, 2.0, 3.0]}
    )


def test_text_column_is_categorical(frame: pd.DataFrame) -> None:
    assert classify_columns(frame)["categorical_columns"] == ["city"]


@pytest.mark.parametrize("unit", ["ns", "us", "s"])
def test_overview_counts_text_and_dates(frame: pd.DataFrame, unit: str) -> None:
    frame["sold_at"] = frame["sold_at"].astype(f"datetime64[{unit}]")
    overview = dataset_overview(frame)
    assert overview["categorical_columns"] == 1
    assert overview["datetime_columns"] == 1
    assert overview["numeric_columns"] == 1


def test_text_column_has_top_categories(frame: pd.DataFrame) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        top = top_categories(frame)
    assert top["category"].iloc[0] == "Recife"
    assert top["count"].iloc[0] == 2


def test_default_text_type_has_a_portuguese_label() -> None:
    assert str(pd.Series(["a"]).dtype) in _DTYPE_LABELS_PT
    assert _DTYPE_LABELS_PT["str"] == _DTYPE_LABELS_PT["object"]


def test_review_comment_flag_accepts_orders_without_comments() -> None:
    reviews = pd.DataFrame(
        {
            "order_id": ["a", "b", "c"],
            "review_id": ["1", "2", "3"],
            "review_score": [5, 4, 3],
            "review_creation_date": pd.to_datetime(["2018-01-02"] * 3),
            "review_answer_timestamp": pd.to_datetime(["2018-01-03"] * 3),
            "review_comment_message": [None, " ", "ok"],
        }
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        text = build_reviews_agg(reviews)
        empty = build_reviews_agg(reviews.assign(review_comment_message=float("nan")))
    assert text["has_review_comment"].tolist() == [0, 0, 1]
    assert empty["has_review_comment"].tolist() == [0, 0, 0]


def test_cohort_without_a_valid_first_purchase_is_empty() -> None:
    fact = pd.DataFrame(
        {
            "customer_unique_id": ["a", "b"],
            "order_id": ["1", "2"],
            "order_item_id": [1, 1],
            "order_purchase_timestamp": pd.to_datetime(["2018-01-02", "2018-02-02"]),
            "purchase_cohort_month": ["2018-01", "2018-02"],
            "cohort_order_month_number": [1, 1],
            "total_item_value": [10.0, 20.0],
            "is_delayed": [False, False],
        }
    )
    assert build_cohort_slice(fact).empty
