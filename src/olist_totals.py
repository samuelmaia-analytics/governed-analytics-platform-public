"""Totals of the public Olist data for the dashboard, without individual rows.

Every published group has at least ``MIN_GROUP`` orders, customers or sellers.
Smaller groups are merged. The file is only read when its exact SHA-256 has a
public authorization.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from src.delivery_metrics import DELIVERY_COLUMNS, DELIVERY_STATES
from src.public_distribution_authorization import (
    public_distribution_artifact_authorized,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TOTALS_PATH = "data/public/olist_totals_v1.json"
TOTALS_PURPOSE = "olist_totals_dashboard"
MIN_GROUP = 10
# Complete months only. Outside them there are too few orders to publish.
FIRST_MONTH, LAST_MONTH = "2017-01", "2018-08"
REPURCHASE_DAYS = (90, 180, 365)
TIERS = ("long_tail", "scaled", "core", "strategic")
REGIONS = {
    "Norte": ("AC", "AM", "AP", "PA", "RO", "RR", "TO"),
    "Nordeste": ("AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"),
    "Centro-Oeste": ("DF", "GO", "MS", "MT"),
    "Sudeste": ("ES", "MG", "RJ", "SP"),
    "Sul": ("PR", "RS", "SC"),
}
_REGION_BY_STATE = {state: region for region, states in REGIONS.items() for state in states}

Records = list[dict[str, Any]]


def _delivery_states(items: pd.DataFrame) -> pd.Series:
    with duckdb.connect() as connection:
        connection.register("items", items.loc[:, list(DELIVERY_COLUMNS)])
        states = connection.execute(
            "with states as (" + DELIVERY_STATES.format(source="items") + """)
            select order_id, case when count(*) = 1 then min(delivery_state) end as state
            from states group by order_id"""
        ).df()
    return states.set_index("order_id")["state"]


def _merge_small(
    frame: pd.DataFrame, key: str, size: str, other: str = "other"
) -> pd.DataFrame:
    """Merge groups below the minimum, and the next smallest if that is not enough."""
    ordered = frame.sort_values([size, key])
    small = int((ordered[size] < MIN_GROUP).sum())
    if not small:
        return frame
    while small < len(ordered) and (small < 2 or ordered[size].iloc[:small].sum() < MIN_GROUP):
        small += 1
    merged = ordered.iloc[:small].drop(columns=key).sum().to_frame().T
    merged[key] = other
    kept = ordered.iloc[small:]
    return pd.concat([kept, merged.astype(kept.drop(columns=key).dtypes)], ignore_index=True)


def _records(frame: pd.DataFrame) -> Records:
    rounded = frame.copy()
    for column in rounded.select_dtypes("float"):
        rounded[column] = rounded[column].round(2)
    return json.loads(rounded.to_json(orient="records", double_precision=2))


def _repurchase(orders: pd.DataFrame, end: pd.Timestamp) -> Records:
    """Share of customers of each quarter with another order on a later day."""
    days = orders[["customer_unique_id", "purchased_at"]].assign(
        day=orders["purchased_at"].dt.normalize()
    )
    first = days.groupby("customer_unique_id")["day"].min().rename("first_day")
    later = days.join(first, on="customer_unique_id")
    second = later[later["day"] > later["first_day"]].groupby("customer_unique_id")["day"].min()
    customers = first.to_frame().join(second.rename("second_day"))
    customers = customers[customers["first_day"] >= f"{FIRST_MONTH}-01"]
    quarter = customers["first_day"].dt.to_period("Q")
    rows: Records = []
    for period, group in customers.groupby(quarter):
        if len(group) < MIN_GROUP:
            raise ValueError("A quarter has fewer customers than the minimum.")
        row: dict[str, Any] = {"quarter": str(period), "customers": len(group)}
        gap = (group["second_day"] - group["first_day"]).dt.days
        for limit in REPURCHASE_DAYS:
            # Without the full window for every customer, the share would be too low.
            observed = group["first_day"].max() + pd.Timedelta(days=limit) <= end
            row[f"within_{limit}"] = int((gap <= limit).sum()) if observed else None
        rows.append(row)
    return rows


def build_totals(items: pd.DataFrame) -> dict[str, Any]:
    """Return the totals from the internal order-item table."""
    items = items.assign(
        month=items["order_purchase_timestamp"].dt.strftime("%Y-%m"),
        # Same rule as the pipeline and the SQL: a missing amount counts as zero.
        gmv=items["price"].fillna(0) + items["freight_value"].fillna(0),
    )
    everything = items.drop_duplicates("order_id").assign(
        purchased_at=lambda frame: frame["order_purchase_timestamp"]
    )
    scoped = items[items["month"].between(FIRST_MONTH, LAST_MONTH)]
    states = _delivery_states(scoped)
    per_order = scoped.groupby("order_id").agg(gmv=("gmv", "sum"), items=("gmv", "size"))
    orders = scoped.drop_duplicates("order_id").set_index("order_id")[
        ["month", "customer_state", "customer_unique_id", "review_score_mean"]
    ].join(per_order)
    orders["region"] = orders["customer_state"].map(_REGION_BY_STATE)
    if orders["region"].isna().any():
        raise ValueError("Unknown customer state.")
    state = states.reindex(orders.index)
    orders["evaluable"] = state.isin(["late", "on_time"]).astype(int)
    orders["late"] = state.eq("late").astype(int)
    score = orders["review_score_mean"].round()
    ratings = [{"score": value, "orders": int(score.eq(value).sum())} for value in range(1, 6)]
    if any(row["orders"] < MIN_GROUP for row in ratings):
        raise ValueError("A rating has fewer orders than the minimum.")
    orders["orders"] = 1
    measures = ["orders", "items", "gmv", "evaluable", "late"]

    monthly = orders.groupby(["month", "region"])[measures].sum().reset_index()
    if (monthly["orders"] < MIN_GROUP).any():
        raise ValueError("A month and region has fewer orders than the minimum.")
    by_state = orders.groupby("customer_state")[measures].sum().reset_index()
    by_state = _merge_small(by_state.rename(columns={"customer_state": "state"}), "state", "orders")

    labelled = scoped.assign(
        category=scoped["product_category_name_english"].fillna("unknown").astype(str)
    )
    categories = labelled.groupby("category").agg(
        orders=("order_id", "nunique"), items=("gmv", "size"), gmv=("gmv", "sum")
    ).reset_index()
    # An order can have several categories, so orders do not add up after a merge.
    small = categories.loc[categories["orders"] < MIN_GROUP, "category"]
    categories = _merge_small(categories, "category", "orders")
    if len(small):
        kept = set(categories["category"]) - {"other"}
        merged = labelled.loc[~labelled["category"].isin(kept), "order_id"].nunique()
        if merged < MIN_GROUP:
            raise ValueError("The merged categories are still too small.")
        categories.loc[categories["category"].eq("other"), "orders"] = merged
    names = (
        labelled.dropna(subset=["product_category_name"])
        .groupby("category")["product_category_name"].first().to_dict()
    )
    categories["label_pt"] = categories["category"].map(
        {**names, "other": "outras", "unknown": "sem categoria"}
    )

    pairs = scoped.drop_duplicates(["seller_id", "order_id"]).assign(
        evaluable=lambda frame: frame["order_id"].map(orders["evaluable"]),
        late=lambda frame: frame["order_id"].map(orders["late"]),
    )
    sellers = pairs.groupby("seller_id").agg(
        state=("seller_state", "first"), orders=("order_id", "size"),
        evaluable=("evaluable", "sum"), late=("late", "sum"),
    ).join(scoped.groupby("seller_id")["gmv"].sum())
    sellers["sellers"] = 1
    sellers["tier"] = pd.cut(
        sellers["orders"], bins=[-1, 25, 100, 500, float("inf")], labels=list(TIERS)
    ).astype(str)
    columns = ["sellers", "orders", "evaluable", "late", "gmv"]
    tiers = _merge_small(
        sellers.groupby("tier")[columns].sum().reset_index(), "tier", "sellers"
    )
    seller_states = _merge_small(
        sellers.groupby("state")[["sellers", "gmv"]].sum().reset_index(), "state", "sellers"
    )
    ranked = sellers["gmv"].sort_values(ascending=False)
    deciles = [
        {
            "decile": index + 1,
            "sellers": len(part),
            "gmv": round(float(part.sum()), 2),
        }
        for index, part in enumerate(
            ranked.iloc[round(len(ranked) * i / 10): round(len(ranked) * (i + 1) / 10)]
            for i in range(10)
        )
    ]
    if min(row["sellers"] for row in deciles) < MIN_GROUP:
        raise ValueError("A seller decile is smaller than the minimum.")

    end = pd.Period(LAST_MONTH, "M").end_time.normalize()
    return {
        "version": 1,
        "source": {
            "name": "Brazilian E-Commerce Public Dataset by Olist",
            "url": "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce",
            "license": "CC BY-NC-SA 4.0",
            "license_url": "https://creativecommons.org/licenses/by-nc-sa/4.0/",
            "changes": "Cleaned, joined and summed. Small groups merged. No individual rows.",
        },
        "period": {"first": FIRST_MONTH, "last": LAST_MONTH},
        "min_group": MIN_GROUP,
        "totals": {
            "orders": len(orders),
            "items": len(scoped),
            "gmv": round(float(scoped["gmv"].sum()), 2),
            "customers": int(orders["customer_unique_id"].nunique()),
            "sellers": len(sellers),
            "orders_outside_period": len(everything) - len(orders),
        },
        "monthly": _records(monthly.sort_values(["month", "region"])),
        "ratings": ratings,
        "customer_states": _records(by_state.sort_values("gmv", ascending=False)),
        "categories": _records(categories.sort_values("gmv", ascending=False)),
        "seller_tiers": _records(
            tiers.sort_values("tier", key=lambda column: column.map(
                {tier: index for index, tier in enumerate((*TIERS, "other"))}
            ))
        ),
        "seller_states": _records(seller_states.sort_values("gmv", ascending=False)),
        "seller_deciles": deciles,
        "repurchase": _repurchase(
            everything[everything["purchased_at"] < end + pd.Timedelta(days=1)], end
        ),
    }


def totals_bytes(totals: dict[str, Any]) -> bytes:
    return (json.dumps(totals, ensure_ascii=False, indent=1, allow_nan=False) + "\n").encode()


def load_totals(
    root: Path = PROJECT_ROOT,
    authorized: Callable[[Path, str, str, bytes], bool] = public_distribution_artifact_authorized,
) -> dict[str, Any] | None:
    """Return the totals, or None if the exact file has no public authorization."""
    path = root / TOTALS_PATH
    try:
        if path.is_symlink():
            return None
        content = path.read_bytes()
    except OSError:
        return None
    if not authorized(root, TOTALS_PATH, TOTALS_PURPOSE, content):
        return None
    totals = json.loads(content)
    return totals if totals.get("version") == 1 else None
