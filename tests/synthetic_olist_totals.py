"""Synthetic Olist totals for the tests. The approved real file is not distributed here."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pandas as pd

from src import olist_totals

MONTHS = pd.period_range("2017-01", "2018-08", freq="M")
STATES = {"Norte": "PA", "Nordeste": "BA", "Centro-Oeste": "DF", "Sudeste": "SP", "Sul": "PR"}


def synthetic_items() -> pd.DataFrame:
    """Twelve orders per month and region, one of them with two items."""
    rows = []
    number = 0
    for month in MONTHS:
        for state in STATES.values():
            for index in range(12):
                number += 1
                bought = month.start_time + pd.Timedelta(days=index, hours=10)
                late = index == 0
                delivered = bought + pd.Timedelta(days=20 if late else 5)
                for item in range(2 if index == 1 else 1):
                    rows.append({
                        "order_id": f"o{number}",
                        "order_item_id": item + 1,
                        "customer_unique_id": f"c{number}",
                        "customer_state": state,
                        "seller_id": f"s{number % 200}",
                        "seller_state": "SP",
                        "product_category_name": "livros",
                        "product_category_name_english": "books",
                        "order_status": "delivered",
                        "order_purchase_timestamp": bought,
                        "order_delivered_customer_date": delivered,
                        "order_estimated_delivery_date": bought + pd.Timedelta(days=10),
                        "is_delayed": late,
                        "price": 90.0,
                        "freight_value": 10.0,
                        "review_score_mean": float(index % 5 + 1),
                    })
    return pd.DataFrame(rows)


def write_totals(root: Path, content: bytes, digest: str) -> None:
    """Write the file and a grant for the given SHA-256 in a temporary folder."""
    path = root / olist_totals.TOTALS_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    config = root / "config"
    config.mkdir(exist_ok=True)
    grant = {
        "file": olist_totals.TOTALS_PATH, "sha256": digest,
        "purpose": olist_totals.TOTALS_PURPOSE, "audience": "public",
        "status": "Approved", "publication_authorized": True,
    }
    (config / "public_distribution_authorizations.json").write_text(
        json.dumps({"version": 1, "authorizations": [grant]}), encoding="utf-8"
    )
    (config / "public_revocations.json").write_text(
        json.dumps({"version": 1, "revoked_sha256": [], "revoked_artifacts": []}), encoding="utf-8"
    )


def authorized_synthetic_totals(root: Path) -> tuple[dict[str, Any], str]:
    """Return the totals read from an authorized synthetic file, and its SHA-256."""
    content = olist_totals.totals_bytes(olist_totals.build_totals(synthetic_items()))
    digest = hashlib.sha256(content).hexdigest()
    write_totals(root, content, digest)
    totals = olist_totals.load_totals(root)
    assert totals is not None
    return totals, digest
