from __future__ import annotations

import re

import pytest
from streamlit.testing.v1 import AppTest

from app.views import data_catalog, seller_performance


def _eda_app(locale: str) -> None:
    import pandas as pd

    from app.views.eda import render_eda

    rows = 12_345
    frame = pd.DataFrame(
        {
            "tier": ["core"] * (rows - 45) + ["scaled"] * 45,
            "price": [float(i % 97) for i in range(rows)],
        }
    )
    frame.loc[:1_499, "price"] = None
    render_eda(frame, locale)


def _catalog_app(locale: str) -> None:
    import pandas as pd

    from app.views.data_catalog import render_data_catalog

    frame = pd.DataFrame({"order_id": [f"o{i}" for i in range(1_200)]})
    classification = pd.DataFrame(
        {
            "column_name": ["order_id"],
            "lgpd_classification": ["indirect_identifier"],
            "recommended_action": ["keep"],
        }
    )
    render_data_catalog(frame, classification, locale)


def _quality_app(locale: str) -> None:
    import pandas as pd

    from app.views.data_quality import render_data_quality

    results = {
        "checks": [],
        "failed_checks_count": 0,
        "total_rows": 112_650,
        "total_columns": 34,
        "null_pct_by_column": {},
    }
    render_data_quality(results, pd.DataFrame(), locale)


def _run(app, locale: str) -> tuple[list[str], str]:
    page = AppTest.from_function(app, args=(locale,), default_timeout=30).run()
    assert not page.exception
    return [metric.value for metric in page.metric], "\n".join(
        element.value for element in page.markdown
    )


@pytest.mark.parametrize(
    ("locale", "rows", "nulls", "category", "summary"),
    [
        ("en-US", "12,345", "1,500 (12.2%)", "12,300 rows (99.6%)", "**12,345 rows**"),
        (
            "pt-BR",
            "12.345",
            "1.500 (12,2%)",
            "12.300 registros (99,6%)",
            "**12.345 registros**",
        ),
    ],
)
def test_exploratory_page_follows_the_language(
    locale: str, rows: str, nulls: str, category: str, summary: str
) -> None:
    values, text = _run(_eda_app, locale)

    assert values.count(rows) == 2
    # The column analysis opens on "tier", so the null count is checked below.
    assert summary in text
    assert category in text

    page = AppTest.from_function(_eda_app, args=(locale,), default_timeout=30).run()
    page.selectbox(key="eda_column_selector").select("price").run()
    assert nulls in [metric.value for metric in page.metric]


@pytest.mark.parametrize(
    ("app", "locale", "expected"),
    [
        (_catalog_app, "en-US", "**1,200 records**"),
        (_catalog_app, "pt-BR", "**1.200 registros**"),
        (_quality_app, "en-US", "112,650"),
        (_quality_app, "pt-BR", "112.650"),
    ],
)
def test_catalog_and_quality_pages_follow_the_language(
    app, locale: str, expected: str
) -> None:
    values, text = _run(app, locale)

    assert expected in "\n".join([*values, text])
    if locale == "en-US":
        assert not [value for value in values if re.fullmatch(r"\d{1,3}\.\d{3}", value)]


def test_decimal_values_follow_the_language() -> None:
    assert data_catalog._format_percentage(1234.5) == "1.234,50%"
    assert data_catalog._format_percentage(1234.5, is_en=True) == "1,234.50%"
    assert seller_performance._format_percentage(0.163) == "16,3%"
    assert seller_performance._format_percentage(0.163, is_en=True) == "16.3%"
    assert seller_performance._format_delivery_days(12.34) == "12,3 dias"
    assert seller_performance._format_delivery_days(12.34, is_en=True) == "12.3 days"
    assert seller_performance._format_percentage(None, is_en=True) == "Unavailable"
