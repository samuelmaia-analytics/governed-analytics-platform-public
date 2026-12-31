from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd
import pytest

from src import olist_totals
from tests.synthetic_olist_totals import MONTHS, STATES, synthetic_items, write_totals


@pytest.fixture(scope="module")
def items() -> pd.DataFrame:
    return synthetic_items()


@pytest.fixture(scope="module")
def totals(items: pd.DataFrame) -> dict:
    return olist_totals.build_totals(items)


def test_every_section_reconciles_with_the_source(items: pd.DataFrame, totals: dict) -> None:
    gmv = (items["price"] + items["freight_value"]).sum()
    assert totals["totals"]["gmv"] == gmv
    assert totals["totals"]["orders"] == items["order_id"].nunique()
    for section in ("monthly", "customer_states", "categories", "seller_tiers", "seller_states",
                    "seller_deciles"):
        assert sum(row["gmv"] for row in totals[section]) == pytest.approx(gmv), section
    monthly = pd.DataFrame(totals["monthly"])
    assert monthly["orders"].sum() == totals["totals"]["orders"]
    assert monthly["items"].sum() == len(items)
    assert monthly["late"].sum() == len(MONTHS) * len(STATES)
    assert monthly["evaluable"].sum() == totals["totals"]["orders"]
    assert sum(row["orders"] for row in totals["ratings"]) == totals["totals"]["orders"]


def test_no_identifier_and_no_small_group_is_published(items: pd.DataFrame, totals: dict) -> None:
    text = olist_totals.totals_bytes(totals).decode()
    for column in ("order_id", "customer_unique_id", "seller_id"):
        assert column not in text
        assert not any(f'"{value}"' in text for value in items[column].unique())
    for section, size in (("monthly", "orders"), ("customer_states", "orders"),
                          ("categories", "orders"), ("seller_tiers", "sellers"),
                          ("seller_states", "sellers"), ("seller_deciles", "sellers"),
                          ("repurchase", "customers"), ("ratings", "orders")):
        assert min(row[size] for row in totals[section]) >= olist_totals.MIN_GROUP


def test_small_categories_and_states_are_merged(items: pd.DataFrame) -> None:
    changed = items.copy()
    orders = changed["order_id"].drop_duplicates()
    for name, picked in (("rare_a", orders[5:9]), ("rare_b", orders[20:29])):
        changed.loc[changed["order_id"].isin(picked), "product_category_name_english"] = name
    changed.loc[changed["seller_id"].isin(["s1", "s2"]), "seller_state"] = "AC"
    result = olist_totals.build_totals(changed)
    assert {row["category"] for row in result["categories"]} == {"books", "other"}
    assert next(r for r in result["categories"] if r["category"] == "other")["orders"] == 13
    # Merging two sellers is not enough, so the next group joins them.
    assert [(r["state"], r["sellers"]) for r in result["seller_states"]] == [("other", 200)]


def test_a_small_month_stops_the_build(items: pd.DataFrame) -> None:
    first = items["order_purchase_timestamp"].dt.strftime("%Y-%m").eq("2017-01")
    few = first & items["customer_state"].eq("PA") & items["order_purchase_timestamp"].dt.day.gt(5)
    with pytest.raises(ValueError, match="fewer orders"):
        olist_totals.build_totals(items[~few])


def test_a_missing_amount_counts_as_zero_like_in_the_pipeline(items: pd.DataFrame) -> None:
    changed = items.copy()
    changed.loc[changed["order_id"].eq("o1"), "freight_value"] = float("nan")
    changed.loc[changed["order_id"].eq("o3"), "price"] = float("nan")
    expected = changed["price"].sum() + changed["freight_value"].sum()
    result = olist_totals.build_totals(changed)
    assert result["totals"]["gmv"] == pytest.approx(expected)
    assert sum(row["gmv"] for row in result["monthly"]) == pytest.approx(expected)


def test_a_quarter_with_few_customers_stops_the_build(items: pd.DataFrame) -> None:
    changed = items.copy()
    # Many orders in the quarter, all from the same customer.
    quarter = changed["order_purchase_timestamp"].dt.to_period("Q").astype(str).eq("2017Q2")
    changed.loc[quarter, "customer_unique_id"] = "same"
    with pytest.raises(ValueError, match="fewer customers"):
        olist_totals.build_totals(changed)


def test_repurchase_needs_a_later_day_and_the_full_window(items: pd.DataFrame) -> None:
    changed = items.copy()
    # Same customer: one on the same day, one 31 days later.
    same_day = changed.loc[changed["order_purchase_timestamp"].eq("2017-01-01 10:00")]
    first, second = same_day["order_id"].unique()[:2]
    changed.loc[changed["order_id"].eq(second), "customer_unique_id"] = "same_day"
    changed.loc[changed["order_id"].eq(first), "customer_unique_id"] = "same_day"
    third = same_day["order_id"].unique()[2]
    later = changed.loc[changed["order_purchase_timestamp"].eq("2017-02-01 10:00"), "order_id"].iloc[0]
    changed.loc[changed["order_id"].isin([third, later]), "customer_unique_id"] = "returned"
    rows = {row["quarter"]: row for row in olist_totals.build_totals(changed)["repurchase"]}
    assert rows["2017Q1"]["within_90"] == 1
    assert rows["2017Q2"]["within_365"] is not None
    assert rows["2017Q3"]["within_365"] is None
    assert rows["2018Q3"]["within_90"] is None


def test_file_is_read_only_with_a_grant_for_its_exact_bytes(
    tmp_path: Path, totals: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GAP_PUBLIC_REVOCATIONS_PATH", raising=False)
    content = olist_totals.totals_bytes(totals)
    assert olist_totals.load_totals(tmp_path) is None
    write_totals(tmp_path, content, hashlib.sha256(content).hexdigest())
    assert olist_totals.load_totals(tmp_path) == json.loads(content)
    (tmp_path / olist_totals.TOTALS_PATH).write_bytes(content + b" ")
    assert olist_totals.load_totals(tmp_path) is None
