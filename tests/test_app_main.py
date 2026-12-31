from __future__ import annotations

import importlib
import runpy
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

import app.context as context_module
import app.main as main_module


def test_root_entrypoint_uses_product_dashboard_in_public_mode(monkeypatch) -> None:
    received: list[str] = []
    monkeypatch.setenv("GAP_PUBLIC_VISITOR_MODE", "true")
    monkeypatch.setattr(main_module, "main", lambda: received.append("public"))
    monkeypatch.setattr(main_module.st, "navigation", pytest.fail)

    root_entrypoint = Path(__file__).resolve().parents[1] / "app.py"
    runpy.run_path(str(root_entrypoint), run_name="__main__")

    assert received == ["public"]


def test_import_app_main_module_without_errors() -> None:
    module = importlib.import_module("app.main")
    assert module is not None


def test_load_input_dataframe_mocks_io_and_csv_read(monkeypatch) -> None:
    expected = pd.DataFrame({"a": [1], "b": ["x"]})

    class FakeSidebar:
        def header(self, *_args, **_kwargs) -> None:
            return None

        def file_uploader(self, *_args, **_kwargs):
            return SimpleNamespace(name="input.csv")

        def toggle(self, *_args, **_kwargs) -> bool:
            return False

        def caption(self, *_args, **_kwargs) -> None:
            return None

    fake_st = SimpleNamespace(sidebar=FakeSidebar())
    monkeypatch.setattr(context_module, "st", fake_st)
    monkeypatch.setattr(
        context_module.pd, "read_csv", lambda _uploaded: expected.copy()
    )

    result = context_module.load_input_dataframe("pt-BR")
    pd.testing.assert_frame_equal(result, expected)
    assert result.attrs["uses_persisted_governance"] is False


def test_platform_source_distinguishes_published_data_from_sample(monkeypatch) -> None:
    monkeypatch.setattr(
        context_module, "load_dataset", lambda _path: pd.DataFrame({"value": [1]})
    )
    published = context_module._load_platform_dataframe(
        context_module.DEFAULT_PUBLISHED_DATASET
    )
    sample = context_module._load_platform_dataframe(
        context_module.DEFAULT_SAMPLE_DATASET
    )
    assert published.attrs["uses_persisted_governance"] is True
    assert sample.attrs["uses_persisted_governance"] is False


def test_build_context_passes_provenance_as_separate_cache_argument(
    monkeypatch,
) -> None:
    dataframe = pd.DataFrame({"value": [1]})
    dataframe.attrs["uses_persisted_governance"] = False
    calls = []
    original_builder = context_module._build_context_from_dataframe
    monkeypatch.setattr(
        context_module, "load_input_dataframe", lambda _locale: dataframe
    )
    monkeypatch.setattr(
        context_module,
        "_build_context_from_dataframe",
        lambda frame, **kwargs: (
            calls.append((frame, kwargs)),
            original_builder(frame, **kwargs),
        )[1],
    )
    context_module.build_context("pt-BR")
    dataframe.attrs["uses_persisted_governance"] = True
    context_module.build_context("pt-BR")
    assert [kwargs["uses_persisted_governance"] for _, kwargs in calls] == [False, True]


def test_uploaded_parquet_cannot_claim_published_provenance(monkeypatch) -> None:
    dataframe = pd.DataFrame({"value": [1]})
    dataframe.attrs["uses_persisted_governance"] = True
    sidebar = SimpleNamespace(
        header=lambda *_args: None,
        file_uploader=lambda *_args, **_kwargs: SimpleNamespace(name="input.parquet"),
        toggle=lambda *_args, **_kwargs: True,
    )
    monkeypatch.setattr(context_module, "st", SimpleNamespace(sidebar=sidebar))
    monkeypatch.setattr(
        context_module, "_render_data_freshness_sidebar", lambda _locale: None
    )
    monkeypatch.setattr(context_module.pd, "read_parquet", lambda _uploaded: dataframe)
    assert (
        context_module.load_input_dataframe("pt-BR").attrs["uses_persisted_governance"]
        is False
    )


def test_context_for_upload_does_not_write_shared_reports(monkeypatch) -> None:
    dataframe = pd.DataFrame({"value": [1]})
    monkeypatch.setattr(
        context_module, "classify_dataframe_columns", lambda _frame: pd.DataFrame()
    )
    monkeypatch.setattr(
        context_module, "run_data_quality_checks", lambda _frame: {"checks": []}
    )
    monkeypatch.setattr(
        context_module, "generate_data_quality_table", lambda _frame: pd.DataFrame()
    )
    monkeypatch.setattr(
        context_module, "calculate_privacy_risk_score", lambda *_args, **_kwargs: {}
    )
    monkeypatch.setattr(
        "src.report_generator.generate_markdown_reports",
        lambda *_args, **_kwargs: pytest.fail("Upload must not overwrite reports"),
    )
    context = context_module._build_context_from_dataframe.__wrapped__(
        dataframe, uses_persisted_governance=False
    )
    assert context.report_paths == {}
    assert context.uses_persisted_governance is False


def test_main_entrypoints_are_callable() -> None:
    assert callable(main_module.main)
    assert callable(main_module._render_executive_page)
    assert callable(main_module._render_catalog_page)
    assert callable(main_module._render_lgpd_page)
    assert callable(main_module._render_quality_page)
    assert callable(main_module._render_eda_page)
    assert callable(main_module._render_revenue_page)
    assert callable(main_module._render_seller_performance_page)
    assert callable(main_module._render_cohort_retention_page)
    assert callable(main_module._render_genai_page)
    assert callable(main_module._render_assistant_page)
    assert callable(main_module._render_report_page)
    assert callable(main_module._render_control_center_page)
    assert callable(main_module._render_n8n_automation_page)
    assert callable(main_module._render_publication_governance_page)
    assert callable(main_module._render_snowflake_page)


def test_main_builds_navigation_and_runs_selected_page(monkeypatch) -> None:
    calls: list[str] = []
    url_paths: list[str] = []
    navigation_titles: list[str] = []
    registered_pages: list[SimpleNamespace] = []
    eda_calls: list[tuple[object, str]] = []
    context = SimpleNamespace()

    class FakeNavigation:
        def run(self) -> None:
            calls.append("navigation_run")

    class FakeStreamlit:
        @staticmethod
        @contextmanager
        def spinner(_value: str):  # type: ignore[no-untyped-def]
            calls.append("spinner")
            yield

        @staticmethod
        def title(_value: str) -> None:
            calls.append("title")

        @staticmethod
        def caption(_value: str) -> None:
            calls.append("caption")

        @staticmethod
        def Page(fn, **kwargs):  # type: ignore[no-untyped-def]
            calls.append("page")
            url_paths.append(str(kwargs.get("url_path", "")))
            page = SimpleNamespace(
                fn=fn,
                title=str(kwargs.get("title", "")),
                icon=str(kwargs.get("icon", "")),
                url_path=str(kwargs.get("url_path", "")),
            )
            registered_pages.append(page)
            return page

        @staticmethod
        def navigation(*_args, **kwargs):  # type: ignore[no-untyped-def]
            pages = kwargs["pages"]
            if isinstance(pages, dict):
                for section_pages in pages.values():
                    navigation_titles.extend(page.title for page in section_pages)
            else:
                navigation_titles.extend(page.title for page in pages)
            return FakeNavigation()

    monkeypatch.setattr(main_module, "st", FakeStreamlit())
    monkeypatch.setattr(main_module, "build_locale_selector", lambda: "pt-BR")
    monkeypatch.setattr(main_module, "inject_base_styles", lambda: None)
    monkeypatch.setattr(main_module, "build_context", lambda _locale: context)
    monkeypatch.setattr(main_module, "_ensure_semantic_slices", lambda _locale: None)
    monkeypatch.setattr(
        main_module, "_render_executive_page", lambda *_args, **_kwargs: None
    )
    monkeypatch.setattr(
        main_module, "_render_catalog_page", lambda _context, _locale: None
    )
    monkeypatch.setattr(
        main_module, "_render_lgpd_page", lambda _context, _locale: None
    )
    monkeypatch.setattr(
        main_module, "_render_quality_page", lambda _context, _locale: None
    )
    monkeypatch.setattr(
        main_module,
        "_render_eda_page",
        lambda in_context, in_locale: eda_calls.append((in_context, in_locale)),
    )
    monkeypatch.setattr(
        main_module, "_render_revenue_page", lambda _context, _locale: None
    )
    monkeypatch.setattr(
        main_module, "_render_seller_performance_page", lambda _context, _locale: None
    )
    monkeypatch.setattr(
        main_module, "_render_cohort_retention_page", lambda _context, _locale: None
    )
    monkeypatch.setattr(
        main_module, "_render_genai_page", lambda _context, _locale: None
    )
    monkeypatch.setattr(
        main_module, "_render_report_page", lambda _context, _locale: None
    )
    monkeypatch.setattr(
        main_module, "_render_control_center_page", lambda _context, _locale: None
    )
    monkeypatch.setattr(
        main_module, "_render_n8n_automation_page", lambda _context, _locale: None
    )
    monkeypatch.setattr(
        main_module,
        "_render_publication_governance_page",
        lambda _context, _locale: None,
    )
    monkeypatch.setattr(
        main_module, "_render_snowflake_page", lambda _context, _locale: None
    )

    main_module.main()

    assert calls.count("page") == 17
    expected_routes = {
        "Visão geral": "executive-overview",
        "Sobre o projeto": "about-gap",
        "Indicadores anal\u00edticos": "revenue-analytics",
        "Publication Gate": "publication-governance",
        "LGPD e Privacidade": "lgpd-privacy-risk",
        "Qualidade de Dados": "data-quality",
        "Desempenho de vendedores": "seller-performance",
        "Retenção de clientes": "cohort-retention",
        "Contratos e Cat\u00e1logo": "data-catalog",
        "An\u00e1lise Explorat\u00f3ria": "technical-analysis",
        "Evid\u00eancias e rastreabilidade": "governance-report",
        "Central de Controles": "governance-control-center",
        "Automação com n8n": "n8n-automation",
        "Insights GenAI": "genai-insights",
        "Assistente RAG": "governance-assistant",
        "Explorador Snowflake": "snowflake-explorer",
        "Microsoft Fabric": "microsoft-fabric",
    }
    registered_routes = {page.title: page.url_path for page in registered_pages}
    assert len(registered_pages) == len(expected_routes)
    assert len(registered_routes) == len(expected_routes)
    assert len(set(url_paths)) == len(expected_routes)
    assert set(url_paths) == set(expected_routes.values())
    assert registered_routes == expected_routes
    assert "eda" not in url_paths
    assert navigation_titles == [
        "Visão geral",
        "Indicadores analíticos",
        "Desempenho de vendedores",
        "Retenção de clientes",
        "Análise Exploratória",
        "Qualidade de Dados",
        "Contratos e Catálogo",
        "LGPD e Privacidade",
        "Publication Gate",
        "Central de Controles",
        "Evidências e rastreabilidade",
        "Automação com n8n",
        "Insights GenAI",
        "Assistente RAG",
        "Explorador Snowflake",
        "Microsoft Fabric",
        "Sobre o projeto",
    ]
    technical_page = next(
        page
        for page in registered_pages
        if page.title == "An\u00e1lise Explorat\u00f3ria"
    )
    assert technical_page.title == "An\u00e1lise Explorat\u00f3ria"
    assert technical_page.icon == ":material/monitoring:"
    assert technical_page.url_path == "technical-analysis"
    assert callable(technical_page.fn)
    technical_page.fn()
    assert eda_calls == [(context, "pt-BR")]
    assert "navigation_run" in calls


def test_ensure_semantic_slices_returns_when_ready(monkeypatch) -> None:
    monkeypatch.setattr(main_module, "_semantic_slices_ready", lambda: True)

    import src.semantic_layer as semantic_layer

    monkeypatch.setattr(
        semantic_layer,
        "run_semantic_layer",
        lambda: pytest.fail("Semantic layer must not run when slices are ready"),
    )

    main_module._ensure_semantic_slices("pt-BR")


def test_ensure_semantic_slices_handles_missing_data(monkeypatch) -> None:
    sidebar_calls: list[tuple[str, str]] = []
    spinner_calls: list[str] = []

    class FakeSidebar:
        @staticmethod
        def warning(message: str) -> None:
            sidebar_calls.append(("warning", message))

        @staticmethod
        def caption(message: str) -> None:
            sidebar_calls.append(("caption", message))

    class FakeStreamlit:
        sidebar = FakeSidebar()

        @staticmethod
        @contextmanager
        def spinner(_value: str):  # type: ignore[no-untyped-def]
            spinner_calls.append(_value)
            yield

    monkeypatch.setattr(main_module, "st", FakeStreamlit())
    monkeypatch.setattr(main_module, "_semantic_slices_ready", lambda: False)

    import src.semantic_layer as semantic_layer

    def boom() -> None:
        raise FileNotFoundError("missing dataset")

    monkeypatch.setattr(semantic_layer, "run_semantic_layer", boom)

    main_module._ensure_semantic_slices("pt-BR")

    assert spinner_calls, "spinner should be used while attempting materialization"
    assert any(kind == "warning" for kind, _ in sidebar_calls)
    assert any(kind == "caption" for kind, _ in sidebar_calls)


def test_entrypoint_has_no_sibling_pages_folder() -> None:
    # Streamlit reserves this name. With it, the first visit after a restart shows
    # "Page not found" when someone opens the direct link of a page.
    folder = Path(__file__).resolve().parents[1] / "app" / "pages"
    assert not list(folder.glob("*.py"))


def test_locale_selector_follows_the_selected_language() -> None:
    from streamlit.testing.v1 import AppTest

    def page() -> None:
        import streamlit as st

        from app.i18n import build_locale_selector

        st.write(build_locale_selector())

    app = AppTest.from_function(page).run()
    for option, header, label, locale in (
        (None, "Idioma", "Selecione o idioma", "pt-BR"),
        ("English (US)", "Language", "Select language", "en-US"),
        ("Português (Brasil)", "Idioma", "Selecione o idioma", "pt-BR"),
        ("English (US)", "Language", "Select language", "en-US"),
    ):
        if option:
            app.sidebar.selectbox[0].select(option).run()
        # A later rerun must keep the choice after the label changes.
        app.run()
        assert not app.exception
        assert app.sidebar.header[0].value == header
        assert app.sidebar.selectbox[0].label == label
        assert app.markdown[0].value == locale
