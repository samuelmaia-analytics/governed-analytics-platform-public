from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.context import GovernanceAppContext, build_context
from app.views import public_governance
from src.data_quality import run_data_quality_checks
from src.lgpd_classifier import classify_dataframe_columns
from src.publication_gate import (
    OperationalPublicationGateDecision,
    evaluate_operational_publication_gate,
)

LOCALES = ["pt-BR", "en-US"]


@pytest.fixture(autouse=True)
def public_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GAP_PUBLIC_VISITOR_MODE", "true")
    monkeypatch.delenv("GAP_PUBLIC_REVOCATIONS_PATH", raising=False)


@pytest.fixture(scope="module")
def context() -> GovernanceAppContext:
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("GAP_PUBLIC_VISITOR_MODE", "true")
        patch.delenv("GAP_PUBLIC_REVOCATIONS_PATH", raising=False)
        return build_context("pt-BR")


def _gate(
    authorized: bool = True, failed: int = 0
) -> OperationalPublicationGateDecision:
    return evaluate_operational_publication_gate(
        total_checks=2,
        pass_checks=2 - failed,
        warn_checks=0,
        fail_checks=failed,
        critical_failures=0,
        public_authorization_complete=authorized,
    )


def _run(page: str, *args: object) -> AppTest:
    def render(page: str, args: tuple) -> None:
        from app.views import public_governance

        getattr(public_governance, page)(*args)

    app = AppTest.from_function(render, args=(page, args), default_timeout=30).run()
    assert not app.exception
    return app


@pytest.mark.parametrize(
    ("defect", "expected"),
    [
        ("none", set()),
        (
            "duplicate",
            {
                "duplicate_rows",
                "published_primary_key_unique",
                "schema_contract__primary_key_duplicates",
            },
        ),
        (
            "negative",
            {
                "negative_values__total_item_value",
                "published_total_item_value_non_negative",
            },
        ),
        ("status", {"published_status_allowed_values"}),
        ("customer", {"published_customer_key_not_null"}),
    ],
)
def test_each_defect_fails_only_its_own_checks(
    context: GovernanceAppContext, defect: str, expected: set[str]
) -> None:
    before = context.df.head(5).copy()
    results = run_data_quality_checks(
        public_governance.break_rows(context.df, defect),
        dataset_name="fact_orders_dashboard",
    )
    assert {
        c["check_name"] for c in results["checks"] if c["status"] == "FAIL"
    } == expected
    assert context.df.head(5).equals(before)


@pytest.mark.parametrize("locale", LOCALES)
def test_quality_page_blocks_the_chosen_defect(
    context: GovernanceAppContext, locale: str
) -> None:
    app = _run("render_public_quality", context.df, context.quality_results, locale)
    assert app.metric[1].value in {"62 de 62", "62 of 62"}
    assert len(app.error) == 1
    app.selectbox(key=f"quality_defect_{locale}").set_value("none").run()
    assert not app.exception
    assert not app.error and len(app.success) == 1


def test_quality_page_does_not_show_server_paths(context: GovernanceAppContext) -> None:
    app = _run("render_public_quality", context.df, context.quality_results, "pt-BR")
    for table in (*app.table, *app.dataframe):
        text = table.value.to_csv()
        assert "contracts" not in text and ":\\" not in text


def test_every_check_and_reason_has_a_portuguese_text(
    context: GovernanceAppContext,
) -> None:
    for check in context.quality_results["checks"]:
        assert (
            public_governance._check_name(check["check_name"], False)
            != check["check_name"]
        )
    for reason in classify_dataframe_columns(context.df)["reason"]:
        translated = public_governance._reason(reason, False)
        assert (
            "Column" not in translated
            and "matched" not in translated
            and "skipped" not in translated
        )


@pytest.mark.parametrize("locale", LOCALES)
def test_gate_page_uses_the_project_rule(locale: str) -> None:
    app = _run("render_public_gate", _gate(), locale)
    assert len(app.warning) == 1
    app.slider(key="gate_risk").set_value(59).run()
    assert len(app.success) == 1 and not app.warning
    app.slider(key="gate_quality").set_value(79).run()
    assert len(app.warning) == 1
    app.toggle(key="gate_sensitive").set_value(True).run()
    assert len(app.error) == 1
    assert not app.exception


@pytest.mark.parametrize(
    ("gate", "expected"),
    [
        (_gate(), "Aprovado"),
        (_gate(authorized=False), "Bloqueado"),
        (_gate(failed=1), "Bloqueado"),
    ],
)
def test_gate_page_shows_the_decision_of_the_sample(
    gate: OperationalPublicationGateDecision, expected: str
) -> None:
    app = _run("render_public_gate", gate, "pt-BR")
    assert app.metric[0].value == expected
    assert not _run("render_public_gate", None, "pt-BR").metric


@pytest.mark.parametrize("locale", LOCALES)
def test_control_center_reports_each_control(
    context: GovernanceAppContext, locale: str
) -> None:
    approved = _gate()
    args = (context.classification_df, context.risk_result, context.quality_results)
    assert (
        _run("render_public_controls", *args, approved, locale).metric[0].value[0]
        == "6"
    )
    # Without the authorization, or with a critical failure, the control is not met.
    assert _run("render_public_controls", *args, None, locale).metric[0].value[0] == "5"
    broken = run_data_quality_checks(
        public_governance.break_rows(context.df, "customer"),
        dataset_name="fact_orders_dashboard",
    )
    assert (
        _run("render_public_controls", *args[:2], broken, approved, locale)
        .metric[0]
        .value[0]
        == "5"
    )


@pytest.mark.parametrize("locale", LOCALES)
def test_privacy_and_catalog_pages(context: GovernanceAppContext, locale: str) -> None:
    app = _run(
        "render_public_privacy", context.classification_df, context.risk_result, locale
    )
    assert app.metric[0].value == "53 / 100"
    assert len(app.table[0].value) == 5
    app = _run("render_public_catalog", context.df, context.classification_df, locale)
    assert len(app.dataframe[0].value) == 34
    app.text_input(key="public_catalog_search").set_value("seller_").run()
    assert not app.exception
    names = app.dataframe[0].value.iloc[:, 0]
    assert len(names) and names.str.contains("seller_").all()
    # The search is plain text, not a pattern.
    app.text_input(key="public_catalog_search").set_value("(").run()
    assert not app.exception and len(app.info) == 1


@pytest.mark.parametrize("locale", LOCALES)
def test_evidence_page_shows_only_what_was_confirmed(
    monkeypatch: pytest.MonkeyPatch, locale: str
) -> None:
    monkeypatch.setattr(public_governance, "load_totals", lambda _root: {"version": 1})
    paths = (
        public_governance.PROJECT_ROOT / public_governance.TOTALS_PATH,
        public_governance.DEFAULT_PUBLIC_DEMO_DATASET,
    )
    app = _run("render_public_evidence", [("semantic_layer", "Texto aprovado")], locale)
    assert [code.value for code in app.code] == [
        hashlib.sha256(path.read_bytes()).hexdigest() for path in paths
    ]
    assert app.expander[0].markdown[0].value == "Texto aprovado"
    assert not app.warning and not app.info
    monkeypatch.setattr(
        public_governance, "public_demo_authorization_complete", lambda _root: False
    )
    monkeypatch.setattr(public_governance, "load_totals", lambda _root: None)
    app = _run("render_public_evidence", [], locale)
    assert not app.code and len(app.warning) == 2 and len(app.info) == 1


def test_evidence_shows_the_hash_of_the_file_in_use(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    name = "data/samples/gap_public_demo_synthetic_v1.parquet"
    current = hashlib.sha256(b"current").hexdigest()
    grants = [
        {
            "file": name,
            "sha256": digest,
            "purpose": "synthetic_demo_preview",
            "audience": "public",
            "status": "Approved",
            "publication_authorized": True,
        }
        for digest in ("0" * 64, current)
    ]
    (tmp_path / name).parent.mkdir(parents=True)
    (tmp_path / name).write_bytes(b"current")
    (tmp_path / "config").mkdir()
    (tmp_path / "config/public_distribution_authorizations.json").write_text(
        json.dumps({"version": 1, "authorizations": grants})
    )
    (tmp_path / "config/public_revocations.json").write_text(
        json.dumps({"version": 1, "revoked_sha256": ["0" * 64], "revoked_artifacts": []})
    )
    monkeypatch.setattr(public_governance, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(
        public_governance, "DEFAULT_PUBLIC_DEMO_DATASET", tmp_path / name
    )
    app = _run("render_public_evidence", [], "pt-BR")
    assert [code.value for code in app.code] == [current]


def test_exploratory_page_opens(context: GovernanceAppContext) -> None:
    app = _run("render_public_eda", context.df.head(500), "en-US")
    assert app.title[0].value == "Exploratory analysis"


def test_public_mode_opens_the_public_pages(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.main as main

    context = type(
        "Context",
        (),
        {
            name: name
            for name in (
                "df",
                "classification_df",
                "risk_result",
                "quality_results",
                "quality_table",
                "public_distribution_gate",
            )
        },
    )()
    calls: list[str] = []
    pages = {
        "_render_catalog_page": "catalog",
        "_render_lgpd_page": "privacy",
        "_render_quality_page": "quality",
        "_render_eda_page": "eda",
        "_render_control_center_page": "controls",
    }
    for name in pages.values():
        monkeypatch.setattr(
            main, f"render_public_{name}", lambda *_args, name=name: calls.append(name)
        )
    for function in pages:
        getattr(main, function)(context, "pt-BR")
    assert calls == list(pages.values())


def test_choices_follow_the_language() -> None:
    def page() -> None:
        import streamlit as st

        from app.context import build_context
        from app.views.public_governance import (
            render_public_catalog,
            render_public_quality,
        )

        locale = st.radio("locale", ["pt-BR", "en-US"], key="locale")
        context = build_context("pt-BR")
        render_public_quality(context.df, context.quality_results, locale)
        render_public_catalog(context.df, context.classification_df, locale)

    app = AppTest.from_function(page, default_timeout=30).run()
    before = {box.key for box in (*app.selectbox, *app.multiselect)}
    app.radio(key="locale").set_value("en-US").run()
    assert not app.exception
    after = {box.key for box in (*app.selectbox, *app.multiselect)}
    # The browser keeps the old label when the key does not change.
    assert before and not before & after
